"""Strict, dependency-free JSONL protocol for the E0 agent/evaluator boundary.

This module validates serialized data only. It does not launch processes or
claim that a subprocess is an OS-level security sandbox.
"""
from __future__ import annotations

import json
import math
from typing import Any

PROTOCOL_VERSION = "awia-e0-jsonl-v1"
MAX_LINE_BYTES = 16_384
MAX_NESTING_DEPTH = 12
_MAX_EPISODE_ID_LENGTH = 128
_MAX_SEQUENCE = 2**63 - 1

_ENVELOPE_KEYS = {"protocol", "episode_id", "sequence", "kind", "payload"}
_OBSERVATION_KEYS = {
    "observation", "probe_result", "feedback", "step", "remaining_steps",
    "remaining_interaction_budget", "request_token",
}
_TERMINAL_KEYS = {
    "reason", "step", "remaining_steps", "remaining_interaction_budget",
}
_FEEDBACK_KEYS = {
    "action_id", "reward", "generated_at", "scheduled_due_at",
    "actual_delivered_at", "terminal_drain_delay",
}
_ACTION_KEYS = {
    "task": {"type", "action", "request_token"},
    "probe": {"type", "channel", "request_token"},
    "intervene": {"type", "action", "value", "request_token"},
}


class ProtocolError(ValueError):
    """Raised when a JSONL message violates the E0 wire contract."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _require_int(value: Any, name: str, *, minimum: int = 0) -> None:
    if not _is_int(value) or value < minimum:
        raise ProtocolError(f"{name} must be an integer >= {minimum}")


def _require_request_token(value: Any) -> None:
    if not isinstance(value, str) or not value or len(value) > 128:
        raise ProtocolError("request_token must be a non-empty string of at most 128 characters")


def _require_finite_number(value: Any, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProtocolError(f"{name} must be a finite number")
    if not math.isfinite(value):
        raise ProtocolError(f"{name} must be a finite number")


def _object_without_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ProtocolError(f"non-finite JSON constant is forbidden: {value}")


def _check_depth(value: Any, depth: int = 0) -> None:
    if depth > MAX_NESTING_DEPTH:
        raise ProtocolError("JSON nesting depth exceeded")
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise ProtocolError("JSON object keys must be strings")
            _check_depth(child, depth + 1)
    elif isinstance(value, list):
        for child in value:
            _check_depth(child, depth + 1)


def _exact_keys(value: Any, expected: set[str], name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProtocolError(f"{name} must be an object")
    if any(not isinstance(key, str) for key in value):
        raise ProtocolError(f"{name} keys must be strings")
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ProtocolError(f"{name} fields mismatch; missing={missing}, extra={extra}")
    return value


def _validate_feedback(value: Any) -> None:
    item = _exact_keys(value, _FEEDBACK_KEYS, "feedback")
    _require_int(item["action_id"], "feedback.action_id", minimum=1)
    _require_finite_number(item["reward"], "feedback.reward")
    for field in ("generated_at", "scheduled_due_at", "actual_delivered_at",
                  "terminal_drain_delay"):
        _require_int(item[field], f"feedback.{field}")
    if item["scheduled_due_at"] < item["generated_at"]:
        raise ProtocolError("feedback due time precedes generation")
    if item["actual_delivered_at"] < item["scheduled_due_at"]:
        raise ProtocolError("feedback delivered before scheduled due time")


def validate_message(message: Any, *, expected_episode_id: str | None = None,
                     expected_sequence: int | None = None,
                     direction: str = "either") -> dict[str, Any]:
    """Validate one decoded message and return the same mapping.

    direction may be "agent_to_evaluator", "evaluator_to_agent", or "either".
    """
    envelope = _exact_keys(message, _ENVELOPE_KEYS, "envelope")
    if envelope["protocol"] != PROTOCOL_VERSION:
        raise ProtocolError("unsupported protocol version")
    episode_id = envelope["episode_id"]
    if (not isinstance(episode_id, str) or not episode_id
            or len(episode_id) > _MAX_EPISODE_ID_LENGTH):
        raise ProtocolError("invalid episode_id")
    if expected_episode_id is not None and episode_id != expected_episode_id:
        raise ProtocolError("episode_id mismatch")
    sequence = envelope["sequence"]
    _require_int(sequence, "sequence")
    if sequence > _MAX_SEQUENCE:
        raise ProtocolError("sequence exceeds supported range")
    if expected_sequence is not None and sequence != expected_sequence:
        raise ProtocolError("sequence mismatch")

    kind, payload = envelope["kind"], envelope["payload"]
    if direction not in {"either", "agent_to_evaluator", "evaluator_to_agent"}:
        raise ProtocolError("invalid protocol direction")

    if kind == "action":
        if direction == "evaluator_to_agent":
            raise ProtocolError("action is not valid in evaluator-to-agent direction")
        if (not isinstance(payload, dict)
                or not isinstance(payload.get("type"), str)
                or payload.get("type") not in _ACTION_KEYS):
            raise ProtocolError("unknown action type")
        action_type = payload["type"]
        action = _exact_keys(payload, _ACTION_KEYS[action_type], "action payload")
        _require_request_token(action["request_token"])
        if action_type in {"task", "intervene"}:
            _require_int(action["action"], "action.action")
        if action_type == "probe":
            _require_int(action["channel"], "action.channel")
        if action_type == "intervene":
            _require_int(action["value"], "action.value")
    elif kind == "observation":
        if direction == "agent_to_evaluator":
            raise ProtocolError("observation is not valid in agent-to-evaluator direction")
        item = _exact_keys(payload, _OBSERVATION_KEYS, "observation payload")
        _require_request_token(item["request_token"])
        _require_int(item["observation"], "observation.observation")
        if item["probe_result"] is not None:
            _require_int(item["probe_result"], "observation.probe_result")
        if not isinstance(item["feedback"], list):
            raise ProtocolError("observation.feedback must be an array")
        for feedback in item["feedback"]:
            _validate_feedback(feedback)
        for field in ("step", "remaining_steps", "remaining_interaction_budget"):
            _require_int(item[field], f"observation.{field}")
    elif kind == "terminal":
        if direction == "agent_to_evaluator":
            raise ProtocolError("terminal is not valid in agent-to-evaluator direction")
        item = _exact_keys(payload, _TERMINAL_KEYS, "terminal payload")
        if not isinstance(item["reason"], str) or not item["reason"]:
            raise ProtocolError("terminal.reason must be a non-empty string")
        for field in ("step", "remaining_steps", "remaining_interaction_budget"):
            _require_int(item[field], f"terminal.{field}")
    elif kind == "feedback":
        if direction == "agent_to_evaluator":
            raise ProtocolError("feedback is not valid in agent-to-evaluator direction")
        _validate_feedback(_exact_keys(payload, _FEEDBACK_KEYS, "feedback payload"))
    else:
        raise ProtocolError("unknown message kind")
    return envelope


def decode_line(line: str | bytes, *, expected_episode_id: str | None = None,
                expected_sequence: int | None = None,
                direction: str = "either") -> dict[str, Any]:
    """Decode and validate exactly one bounded UTF-8 JSONL record."""
    if isinstance(line, bytes):
        if len(line) > MAX_LINE_BYTES:
            raise ProtocolError("message exceeds maximum line size")
        try:
            text = line.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ProtocolError("message is not valid UTF-8") from exc
    elif isinstance(line, str):
        try:
            encoded = line.encode("utf-8", errors="strict")
        except UnicodeEncodeError as exc:
            raise ProtocolError("message is not valid UTF-8") from exc
        if len(encoded) > MAX_LINE_BYTES:
            raise ProtocolError("message exceeds maximum line size")
        text = line
    else:
        raise ProtocolError("line must be str or bytes")

    if text.endswith("\n"):
        text = text[:-1]
    if text.endswith("\r") or "\n" in text or "\r" in text:
        raise ProtocolError("exactly one JSONL record is required")
    try:
        message = json.loads(
            text,
            object_pairs_hook=_object_without_duplicates,
            parse_constant=_reject_constant,
        )
    except ProtocolError:
        raise
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise ProtocolError("malformed JSON message") from exc
    _check_depth(message)
    return validate_message(
        message,
        expected_episode_id=expected_episode_id,
        expected_sequence=expected_sequence,
        direction=direction,
    )


def encode_line(*, episode_id: str, sequence: int, kind: str,
                payload: dict[str, Any], direction: str = "either") -> bytes:
    """Validate and encode one JSONL record, including its trailing newline."""
    message = {
        "protocol": PROTOCOL_VERSION,
        "episode_id": episode_id,
        "sequence": sequence,
        "kind": kind,
        "payload": payload,
    }
    _check_depth(message)
    validate_message(message, direction=direction)
    try:
        encoded = json.dumps(
            message, ensure_ascii=False, allow_nan=False,
            separators=(",", ":"), sort_keys=True,
        ).encode("utf-8") + b"\n"
    except (TypeError, ValueError) as exc:
        raise ProtocolError("message is not JSON serializable") from exc
    if len(encoded) > MAX_LINE_BYTES:
        raise ProtocolError("message exceeds maximum line size")
    return encoded
