import os
import sys
import time

import pytest

from awia.e0 import E0Config, E0Environment, generate_rule
from awia.e0_process import E0ProcessSupervisor
from awia.e0_protocol import ProtocolError


def worker_command(policy_source='lambda observation: {"type": "task", "action": 0}'):
    script = (
        "import sys; sys.path.insert(0, 'src'); "
        "from awia.e0_worker import run_worker; "
        f"run_worker({policy_source})"
    )
    return [sys.executable, "-c", script]


def make_environment(*, n_actions=2, max_steps=2, delay=3):
    rule = generate_rule(
        123, n_states=4, n_actions=n_actions,
        n_observation_symbols=2, n_probe_channels=0,
    )
    return E0Environment(
        rule,
        E0Config(
            initial_state=0,
            max_steps=max_steps,
            interaction_budget=max_steps * 2,
            reward_delay_min=delay,
            reward_delay_max=delay,
        ),
        seed=9,
    )


def test_subprocess_adapter_runs_episode_and_drains_terminal_feedback():
    env = make_environment()
    with E0ProcessSupervisor(worker_command(), timeout_seconds=2.0) as supervisor:
        result = supervisor.run_episode(env)
        assert result.terminal_reason == "horizon_exhausted"
        assert result.steps == 2
        assert result.actions == 2
        assert result.feedback_events == 2
        assert result.bytes_to_agent > 0
        assert result.bytes_from_agent > 0
        assert result.action_wait_seconds >= 0
        assert env.done


def test_worker_does_not_inherit_evaluator_environment_variables(monkeypatch):
    monkeypatch.setenv("AWIA_E0_SECRET_SENTINEL", "must-not-cross-boundary")
    policy = (
        "lambda observation: {"
        "'type': 'task', "
        "'action': 1 if __import__('os').environ.get('AWIA_E0_SECRET_SENTINEL') else 0"
        "}"
    )
    env = make_environment(n_actions=1, max_steps=1, delay=0)
    with E0ProcessSupervisor(worker_command(policy), timeout_seconds=2.0) as supervisor:
        result = supervisor.run_episode(env)
    assert result.actions == 1


def test_worker_timeout_fails_closed_and_terminates_process():
    script = "import time; time.sleep(5)"
    env = make_environment(max_steps=1, delay=0)
    supervisor = E0ProcessSupervisor([sys.executable, "-c", script], timeout_seconds=0.1)
    with pytest.raises(TimeoutError, match="timed out"):
        supervisor.run_episode(env)
    assert supervisor.process is not None
    assert supervisor.process.poll() is not None
    supervisor.close()


def test_malformed_worker_output_is_rejected():
    script = "import sys; sys.stdin.readline(); print('not-json', flush=True)"
    env = make_environment(max_steps=1, delay=0)
    with E0ProcessSupervisor([sys.executable, "-c", script], timeout_seconds=2.0) as supervisor:
        with pytest.raises(ProtocolError):
            supervisor.run_episode(env)


def test_invalid_action_is_rejected_before_next_environment_transition():
    policy = "lambda observation: {'type': 'task', 'action': 999}"
    env = make_environment(max_steps=1, delay=0)
    with E0ProcessSupervisor(worker_command(policy), timeout_seconds=2.0) as supervisor:
        with pytest.raises(ProtocolError, match="invalid or out-of-range"):
            supervisor.run_episode(env)
    assert len(env.evaluator_records()) == 0


def test_supervisor_rejects_action_with_wrong_observation_challenge_token():
    script = """
import json, sys
sys.path.insert(0, 'src')
from awia.e0_protocol import decode_line, encode_line
message = decode_line(sys.stdin.buffer.readline(), direction='evaluator_to_agent')
payload = {'type': 'task', 'action': 0, 'request_token': 'guessed-or-stale-token'}
sys.stdout.buffer.write(encode_line(
    episode_id=message['episode_id'], sequence=0, kind='action',
    payload=payload, direction='agent_to_evaluator'))
sys.stdout.buffer.flush()
"""
    env = make_environment(max_steps=1, delay=0)
    with E0ProcessSupervisor([sys.executable, "-c", script], timeout_seconds=2.0) as supervisor:
        with pytest.raises(ProtocolError, match="current observation request"):
            supervisor.run_episode(env)
    assert len(env.evaluator_records()) == 0


def test_supervisor_rejects_buffered_action_from_previous_observation():
    script = """
import sys
sys.path.insert(0, 'src')
from awia.e0_protocol import decode_line, encode_line
first = decode_line(sys.stdin.buffer.readline(), direction='evaluator_to_agent')
token = first['payload']['request_token']
for sequence in (0, 1):
    sys.stdout.buffer.write(encode_line(
        episode_id=first['episode_id'], sequence=sequence, kind='action',
        payload={'type': 'task', 'action': 0, 'request_token': token},
        direction='agent_to_evaluator'))
sys.stdout.buffer.flush()
"""
    env = make_environment(max_steps=2, delay=0)
    with E0ProcessSupervisor([sys.executable, "-c", script], timeout_seconds=2.0) as supervisor:
        with pytest.raises(ProtocolError, match="current observation request"):
            supervisor.run_episode(env)
    # Only the action bound to the first observation may execute.
    assert len(env.evaluator_records()) == 1


def test_supervisor_rejects_oversized_worker_output():
    script = "import sys; sys.stdin.readline(); sys.stdout.write('x' * 20000 + '\\n'); sys.stdout.flush()"
    env = make_environment(max_steps=1, delay=0)
    with E0ProcessSupervisor([sys.executable, "-c", script], timeout_seconds=2.0) as supervisor:
        with pytest.raises(ProtocolError, match="maximum line size"):
            supervisor.run_episode(env)
    assert len(env.evaluator_records()) == 0


def test_supervisor_rejects_worker_crash_before_action():
    script = "import sys; sys.stdin.readline(); sys.exit(17)"
    env = make_environment(max_steps=1, delay=0)
    with E0ProcessSupervisor([sys.executable, "-c", script], timeout_seconds=2.0) as supervisor:
        with pytest.raises(ProtocolError, match="exited without an action"):
            supervisor.run_episode(env)
    assert len(env.evaluator_records()) == 0


def test_supervisor_bounds_stdout_flood_and_rejects_unsolicited_actions():
    script = """
import sys
sys.path.insert(0, 'src')
from awia.e0_protocol import decode_line, encode_line
message = decode_line(sys.stdin.buffer.readline(), direction='evaluator_to_agent')
token = message['payload']['request_token']
episode_id = message['episode_id']
first = encode_line(
    episode_id=episode_id, sequence=0, kind='action',
    payload={'type': 'task', 'action': 0, 'request_token': token},
    direction='agent_to_evaluator')
sys.stdout.buffer.write(first)
# Flood unsolicited, replayed actions. The reader queue must remain bounded;
# the evaluator must reject the first stale response and terminate the worker.
flood = encode_line(
    episode_id=episode_id, sequence=1, kind='action',
    payload={'type': 'task', 'action': 0, 'request_token': token},
    direction='agent_to_evaluator')
for _ in range(50000):
    sys.stdout.buffer.write(flood)
sys.stdout.buffer.flush()
"""
    env = make_environment(max_steps=2, delay=0)
    supervisor = E0ProcessSupervisor(
        [sys.executable, "-c", script], timeout_seconds=2.0,
    )
    with pytest.raises(ProtocolError, match="current observation request"):
        supervisor.run_episode(env)
    assert len(env.evaluator_records()) == 1
    assert supervisor.process is not None
    assert supervisor.process.poll() is not None
    supervisor.close()
    assert supervisor._reader is None or not supervisor._reader.is_alive()


def test_supervisor_reuses_worker_without_cross_episode_sequence_contamination():
    env1 = make_environment(max_steps=1, delay=0)
    env2 = make_environment(max_steps=1, delay=0)
    with E0ProcessSupervisor(worker_command(), timeout_seconds=2.0) as supervisor:
        result1 = supervisor.run_episode(env1)
        result2 = supervisor.run_episode(env2)
    assert result1.episode_id != result2.episode_id
    assert result1.actions == result2.actions == 1
    assert env1.done and env2.done


def test_supervisor_write_timeout_kills_worker_that_never_reads_stdin():
    script = "import time; time.sleep(10)"
    supervisor = E0ProcessSupervisor(
        [sys.executable, "-c", script], timeout_seconds=0.15,
    )
    supervisor.start()
    payload = {
        "reason": "x" * 15000,
        "step": 0,
        "remaining_steps": 1,
        "remaining_interaction_budget": 1,
    }
    with pytest.raises(TimeoutError, match="input write timed out"):
        # Each valid record is near the protocol line limit. The child never
        # reads stdin, so eventually the OS pipe fills and write/flush blocks.
        for sequence in range(20):
            supervisor._send(
                episode_id="write-timeout-test",
                sequence=sequence,
                kind="terminal",
                payload=payload,
            )
    assert supervisor.process is not None
    assert supervisor.process.poll() is not None
    supervisor.close()


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group cleanup")
def test_supervisor_timeout_terminates_worker_descendants(tmp_path):
    pid_file = tmp_path / "grandchild.pid"
    child_code = "import time; time.sleep(30)"
    worker_script = (
        "import subprocess,sys,time; "
        "p=subprocess.Popen([sys.executable,'-c'," + repr(child_code) + "]); "
        "open(" + repr(str(pid_file)) + ",'w').write(str(p.pid)); "
        "time.sleep(30)"
    )
    env = make_environment(max_steps=1, delay=0)
    supervisor = E0ProcessSupervisor(
        [sys.executable, "-c", worker_script], timeout_seconds=0.25,
    )
    with pytest.raises(TimeoutError, match="response timed out"):
        supervisor.run_episode(env)
    assert supervisor.process is not None
    assert supervisor.process.poll() is not None
    child_pid = int(pid_file.read_text())
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        try:
            os.kill(child_pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.02)
    else:
        pytest.fail("worker descendant survived process-group termination")
    supervisor.close()


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group cleanup")
def test_supervisor_cleans_descendant_after_worker_leader_exits(tmp_path):
    pid_file = tmp_path / "exited-worker-grandchild.pid"
    child_code = "import time; time.sleep(30)"
    worker_script = (
        "import subprocess,sys; "
        "p=subprocess.Popen([sys.executable,'-c'," + repr(child_code) + "]); "
        "open(" + repr(str(pid_file)) + ",'w').write(str(p.pid))"
    )
    env = make_environment(max_steps=1, delay=0)
    supervisor = E0ProcessSupervisor(
        [sys.executable, "-c", worker_script], timeout_seconds=2.0,
    )
    with pytest.raises(ProtocolError, match="exited without an action"):
        supervisor.run_episode(env)
    child_pid = int(pid_file.read_text())
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        try:
            os.kill(child_pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.02)
    else:
        pytest.fail("worker descendant survived after worker leader exited")
    supervisor.close()


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group cleanup")
def test_supervisor_close_cleans_descendant_after_clean_worker_exit(tmp_path):
    pid_file = tmp_path / "close-grandchild.pid"
    child_code = "import time; time.sleep(30)"
    worker_script = (
        "import subprocess,sys; "
        "p=subprocess.Popen([sys.executable,'-c'," + repr(child_code) + "]); "
        "open(" + repr(str(pid_file)) + ",'w').write(str(p.pid)); "
        "sys.stdin.buffer.read()"
    )
    supervisor = E0ProcessSupervisor(
        [sys.executable, "-c", worker_script], timeout_seconds=2.0,
    )
    supervisor.start()
    deadline = time.monotonic() + 2.0
    while not pid_file.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert pid_file.exists(), "worker did not create descendant"
    child_pid = int(pid_file.read_text())
    supervisor.close()
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        try:
            os.kill(child_pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.02)
    else:
        pytest.fail("worker descendant survived supervisor.close()")
