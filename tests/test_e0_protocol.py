import json

import pytest

from awia.e0_protocol import (
    MAX_LINE_BYTES,
    ProtocolError,
    decode_line,
    encode_line,
)


def action_message(payload=None, **overrides):
    message = {
        "protocol": "awia-e0-jsonl-v1",
        "episode_id": "episode-token-0001",
        "sequence": 0,
        "kind": "action",
        "payload": {"type": "task", "action": 1, "request_token": "request-token-0001"} if payload is None else payload,
    }
    message.update(overrides)
    return message


def line_for(message):
    return json.dumps(message, separators=(",", ":"))


def test_round_trip_agent_action_jsonl():
    encoded = encode_line(
        episode_id="episode-token-0001",
        sequence=0,
        kind="action",
        payload={"type": "intervene", "action": 2, "value": 1, "request_token": "request-token-0001"},
        direction="agent_to_evaluator",
    )
    assert encoded.endswith(b"\n")
    decoded = decode_line(
        encoded,
        expected_episode_id="episode-token-0001",
        expected_sequence=0,
        direction="agent_to_evaluator",
    )
    assert decoded["payload"] == {"type": "intervene", "action": 2, "value": 1, "request_token": "request-token-0001"}


def test_valid_observation_with_delivered_feedback():
    message = {
        "protocol": "awia-e0-jsonl-v1",
        "episode_id": "episode-token-0001",
        "sequence": 4,
        "kind": "observation",
        "payload": {
            "observation": 1,
            "request_token": "request-token-0001",
            "probe_result": None,
            "feedback": [{
                "action_id": 1,
                "reward": 1.0,
                "generated_at": 1,
                "scheduled_due_at": 3,
                "actual_delivered_at": 3,
                "terminal_drain_delay": 0,
            }],
            "step": 3,
            "remaining_steps": 7,
            "remaining_interaction_budget": 12,
        },
    }
    assert decode_line(line_for(message)) == message


@pytest.mark.parametrize("direction", ["agent_to_evaluator", "evaluator_to_agent"])
def test_direction_restrictions(direction):
    message = action_message()
    if direction == "evaluator_to_agent":
        with pytest.raises(ProtocolError):
            decode_line(line_for(message), direction=direction)
    else:
        assert decode_line(line_for(message), direction=direction)["kind"] == "action"


def test_rejects_unknown_envelope_fields():
    message = action_message()
    message["secret"] = "hidden"
    with pytest.raises(ProtocolError):
        decode_line(line_for(message))


def test_rejects_unknown_action_fields():
    message = action_message({"type": "task", "action": 1, "request_token": "request-token-0001", "latent_state": 9})
    with pytest.raises(ProtocolError):
        decode_line(line_for(message), direction="agent_to_evaluator")


def test_rejects_duplicate_json_keys():
    raw = (
        '{"protocol":"awia-e0-jsonl-v1","episode_id":"episode-token-0001",'
        '"sequence":0,"kind":"action","kind":"terminal","payload":'
        '{"type":"task","action":0}}'
    )
    with pytest.raises(ProtocolError, match="duplicate"):
        decode_line(raw)


@pytest.mark.parametrize("raw", [
    '{"protocol":"awia-e0-jsonl-v1","episode_id":"x","sequence":0,'
    '"kind":"action","payload":{"type":"task","action":NaN,"request_token":"request-token-0001"}}',
    '{"protocol":"awia-e0-jsonl-v1","episode_id":"x","sequence":0,'
    '"kind":"action","payload":{"type":"task","action":Infinity,"request_token":"request-token-0001"}}',
])
def test_rejects_non_finite_json_constants(raw):
    with pytest.raises(ProtocolError):
        decode_line(raw)


def test_rejects_bool_for_integer_action_and_sequence():
    message = action_message({"type": "task", "action": True, "request_token": "request-token-0001"})
    with pytest.raises(ProtocolError):
        decode_line(line_for(message))
    message = action_message()
    message["sequence"] = True
    with pytest.raises(ProtocolError):
        decode_line(line_for(message))


def test_rejects_stale_episode_token_and_sequence():
    encoded = encode_line(
        episode_id="episode-token-0001",
        sequence=5,
        kind="action",
        payload={"type": "task", "action": 0, "request_token": "request-token-0001"},
    )
    with pytest.raises(ProtocolError, match="episode_id"):
        decode_line(encoded, expected_episode_id="episode-token-0002")
    with pytest.raises(ProtocolError, match="sequence"):
        decode_line(encoded, expected_sequence=6)


def test_rejects_multiline_input():
    with pytest.raises(ProtocolError):
        decode_line(line_for(action_message()) + "\n" + line_for(action_message()))


def test_rejects_oversized_line():
    with pytest.raises(ProtocolError, match="maximum line size"):
        decode_line(b" " * (MAX_LINE_BYTES + 1))


def test_rejects_invalid_utf8():
    with pytest.raises(ProtocolError, match="UTF-8"):
        decode_line(b"\xff\xfe")


def test_rejects_excessive_nesting():
    nested = "[" * 20 + "0" + "]" * 20
    message = action_message()
    message["payload"] = {"type": "task", "action": 0, "request_token": "request-token-0001", "extra": json.loads(nested)}
    with pytest.raises(ProtocolError, match="nesting"):
        decode_line(line_for(message))


def test_rejects_unknown_kind_and_invalid_action_type():
    message = action_message()
    message["kind"] = "oracle"
    with pytest.raises(ProtocolError):
        decode_line(line_for(message))
    message = action_message({"type": "oracle", "action": 0})
    with pytest.raises(ProtocolError):
        decode_line(line_for(message))


def test_rejects_invalid_feedback_time_order_and_nonfinite_reward():
    message = {
        "protocol": "awia-e0-jsonl-v1",
        "episode_id": "episode-token-0001",
        "sequence": 0,
        "kind": "feedback",
        "payload": {
            "action_id": 1,
            "reward": float("nan"),
            "generated_at": 4,
            "scheduled_due_at": 3,
            "actual_delivered_at": 3,
            "terminal_drain_delay": 0,
        },
    }
    with pytest.raises(ProtocolError):
        decode_line(line_for(message))


def test_rejects_invalid_utf8_surrogate_on_encode():
    with pytest.raises(ProtocolError):
        encode_line(
            episode_id="episode-token-0001",
            sequence=0,
            kind="terminal",
            payload={
                "reason": "\ud800",
                "step": 0,
                "remaining_steps": 0,
                "remaining_interaction_budget": 0,
            },
        )
