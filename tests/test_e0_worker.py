import io
import json
import subprocess
import sys

import pytest

from awia.e0_protocol import ProtocolError, decode_line, encode_line
from awia.e0_worker import run_worker


def evaluator_message(episode, sequence, kind, payload):
    return encode_line(
        episode_id=episode,
        sequence=sequence,
        kind=kind,
        payload=payload,
        direction="evaluator_to_agent",
    )


def observation_payload():
    return {
        "observation": 1,
        "request_token": "request-token-0001",
        "probe_result": None,
        "feedback": [],
        "step": 0,
        "remaining_steps": 4,
        "remaining_interaction_budget": 8,
    }


def terminal_payload():
    return {
        "reason": "horizon_exhausted",
        "step": 4,
        "remaining_steps": 0,
        "remaining_interaction_budget": 3,
    }


def feedback_payload():
    return {
        "action_id": 1,
        "reward": 1.0,
        "generated_at": 1,
        "scheduled_due_at": 3,
        "actual_delivered_at": 3,
        "terminal_drain_delay": 0,
    }


def test_worker_emits_action_and_accepts_terminal_drain_feedback():
    incoming = b"".join([
        evaluator_message("episode-000000000001", 0, "observation", observation_payload()),
        evaluator_message("episode-000000000001", 1, "terminal", terminal_payload()),
        evaluator_message("episode-000000000001", 2, "feedback", feedback_payload()),
    ])
    source, sink = io.BytesIO(incoming), io.BytesIO()
    received_feedback = []
    run_worker(
        lambda observation: {"type": "task", "action": observation["observation"]},
        on_feedback=received_feedback.append,
        source=source,
        sink=sink,
    )
    output = sink.getvalue().splitlines()
    assert len(output) == 1
    action = decode_line(output[0], direction="agent_to_evaluator")
    assert action["sequence"] == 0
    assert action["payload"] == {"type": "task", "action": 1, "request_token": "request-token-0001"}
    assert received_feedback == [feedback_payload()]


def test_worker_rejects_action_request_after_terminal():
    incoming = b"".join([
        evaluator_message("episode-000000000001", 0, "observation", observation_payload()),
        evaluator_message("episode-000000000001", 1, "terminal", terminal_payload()),
        evaluator_message("episode-000000000001", 2, "observation", observation_payload()),
    ])
    with pytest.raises(ProtocolError, match="after terminal"):
        run_worker(lambda _: {"type": "task", "action": 0},
                   source=io.BytesIO(incoming), sink=io.BytesIO())


def test_worker_requires_previous_episode_to_terminate_before_next():
    incoming = b"".join([
        evaluator_message("episode-000000000001", 0, "observation", observation_payload()),
        evaluator_message("episode-000000000002", 0, "observation", observation_payload()),
    ])
    with pytest.raises(ProtocolError, match="before previous terminal"):
        run_worker(lambda _: {"type": "task", "action": 0},
                   source=io.BytesIO(incoming), sink=io.BytesIO())


def test_worker_resets_sequence_counters_for_next_episode():
    incoming = b"".join([
        evaluator_message("episode-000000000001", 0, "observation", observation_payload()),
        evaluator_message("episode-000000000001", 1, "terminal", terminal_payload()),
        evaluator_message("episode-000000000002", 0, "observation", observation_payload()),
    ])
    sink = io.BytesIO()
    run_worker(lambda _: {"type": "task", "action": 0},
               source=io.BytesIO(incoming), sink=sink)
    messages = [decode_line(line, direction="agent_to_evaluator")
                for line in sink.getvalue().splitlines()]
    assert [(m["episode_id"], m["sequence"]) for m in messages] == [
        ("episode-000000000001", 0),
        ("episode-000000000002", 0),
    ]


def test_worker_process_does_not_import_evaluator_module():
    script = """
import sys
from awia.e0_worker import run_worker
assert "awia.e0" not in sys.modules
run_worker(lambda _: {"type": "task", "action": 0})
"""
    incoming = evaluator_message(
        "episode-000000000001", 0, "observation", observation_payload()
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        input=incoming,
        capture_output=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode("utf-8", errors="replace")
    messages = completed.stdout.splitlines()
    assert len(messages) == 1
    decoded = decode_line(messages[0], direction="agent_to_evaluator")
    assert decoded["payload"] == {"type": "task", "action": 0, "request_token": "request-token-0001"}
