"""Agent-side E0 worker loop.

This module deliberately imports no E0 environment, rule, evaluator, or dataset
implementation. It receives only validated JSONL messages and emits validated
action messages. The caller is responsible for launching it as a separate
process and applying any OS-level restrictions.
"""
from __future__ import annotations

import sys
from typing import BinaryIO, Callable

from .e0_protocol import (
    MAX_LINE_BYTES,
    ProtocolError,
    decode_line,
    encode_line,
)

Policy = Callable[[dict], dict]
FeedbackHandler = Callable[[dict], None]


def run_worker(policy: Policy, *, on_feedback: FeedbackHandler | None = None,
               source: BinaryIO | None = None,
               sink: BinaryIO | None = None) -> None:
    """Serve episodes over JSONL streams until EOF.

    Sequence counters are independent per direction and reset for each new
    episode. A new episode is accepted only after the previous episode has
    received its terminal message. Feedback may arrive before or after terminal;
    after terminal it cannot trigger another action.
    """
    source = source or sys.stdin.buffer
    sink = sink or sys.stdout.buffer
    active_episode: str | None = None
    expected_in_sequence = 0
    next_out_sequence = 0
    terminal_seen = False

    while True:
        raw = source.readline(MAX_LINE_BYTES + 1)
        if raw == b"":
            return
        if len(raw) > MAX_LINE_BYTES:
            raise ProtocolError("message exceeds maximum line size")
        message = decode_line(raw, direction="evaluator_to_agent")
        episode_id = message["episode_id"]
        sequence = message["sequence"]
        kind = message["kind"]

        if episode_id != active_episode:
            if active_episode is not None and not terminal_seen:
                raise ProtocolError("new episode started before previous terminal")
            if kind != "observation" or sequence != 0:
                raise ProtocolError("new episode must begin with observation sequence 0")
            active_episode = episode_id
            expected_in_sequence = 0
            next_out_sequence = 0
            terminal_seen = False

        if sequence != expected_in_sequence:
            raise ProtocolError("incoming sequence mismatch")
        expected_in_sequence += 1

        if kind == "observation":
            if terminal_seen:
                raise ProtocolError("observation received after terminal")
            policy_input = dict(message["payload"])
            request_token = policy_input.pop("request_token")
            action_payload = policy(policy_input)
            if not isinstance(action_payload, dict) or "request_token" in action_payload:
                raise ProtocolError("policy must return an action object without protocol metadata")
            action_payload = dict(action_payload)
            action_payload["request_token"] = request_token
            encoded = encode_line(
                episode_id=active_episode,
                sequence=next_out_sequence,
                kind="action",
                payload=action_payload,
                direction="agent_to_evaluator",
            )
            sink.write(encoded)
            sink.flush()
            next_out_sequence += 1
        elif kind == "terminal":
            if terminal_seen:
                raise ProtocolError("duplicate terminal message")
            terminal_seen = True
        elif kind == "feedback":
            if on_feedback is not None:
                on_feedback(message["payload"])
        else:
            raise ProtocolError("unsupported evaluator message kind")
