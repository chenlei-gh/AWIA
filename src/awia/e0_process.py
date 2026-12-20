"""Evaluator-side subprocess supervisor and E0Environment adapter.

The child receives only bounded JSONL messages. This is process separation,
not an OS sandbox: the worker still has the OS permissions granted to its user.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
import queue
import secrets
import signal
import subprocess
import sys
import threading
import time
from typing import Sequence

from .e0 import (
    AgentView,
    E0Environment,
    Feedback,
    InterveneAction,
    ProbeAction,
    TaskAction,
)
from .e0_protocol import (
    MAX_LINE_BYTES,
    ProtocolError,
    decode_line,
    encode_line,
)


@dataclass(frozen=True)
class E0ProcessEpisodeResult:
    episode_id: str
    terminal_reason: str
    steps: int
    actions: int
    feedback_events: int
    bytes_to_agent: int
    bytes_from_agent: int
    action_wait_seconds: float
    wall_seconds: float


class E0ProcessSupervisor:
    """Own a persistent agent process and adapt it to evaluator-owned episodes.

    The command must start an agent worker that calls
    `awia.e0_worker.run_worker(policy)`. No evaluator object is serialized or
    passed to the child. The parent keeps all environment state and validates
    every returned action before calling E0Environment.step().
    """

    def __init__(
        self,
        command: Sequence[str],
        *,
        timeout_seconds: float = 5.0,
        cwd: str | None = None,
    ) -> None:
        if (not isinstance(command, (list, tuple)) or not command
                or any(not isinstance(part, str) or not part for part in command)):
            raise ValueError("command must be a non-empty sequence of strings")
        if (isinstance(timeout_seconds, bool)
                or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
            raise ValueError("timeout_seconds must be a finite positive number")
        if cwd is not None and not isinstance(cwd, str):
            raise ValueError("cwd must be a string or None")
        self.command = tuple(command)
        self.timeout_seconds = float(timeout_seconds)
        self.cwd = cwd
        self._process: subprocess.Popen[bytes] | None = None
        self._stdout_queue: queue.Queue[bytes | BaseException | None] = queue.Queue(maxsize=1)
        self._reader: threading.Thread | None = None
        self._reader_stop = threading.Event()
        self._closed = False
        self._episode_active = False
        self.startup_seconds = 0.0

    @property
    def process(self) -> subprocess.Popen[bytes] | None:
        """Expose process status for trusted harness diagnostics, not to the agent."""
        return self._process

    def start(self) -> None:
        if self._closed:
            raise RuntimeError("supervisor is closed")
        if self._process is not None:
            if self._process.poll() is None:
                return
            raise RuntimeError("agent worker has exited")
        started = time.monotonic()
        # Deliberately do not inherit the evaluator's environment variables.
        # A production deployment should replace this minimal allowlist with a
        # reviewed, deployment-specific environment contract.
        child_env = {"PATH": os.defpath, "PYTHONIOENCODING": "utf-8"}
        try:
            process = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=self.cwd,
                env=child_env,
                bufsize=0,
                close_fds=True,
                # On POSIX, isolate the worker in its own process group so
                # timeout cleanup can include descendants, not only the leader.
                start_new_session=(os.name == "posix"),
            )
        except OSError as exc:
            raise RuntimeError("could not start agent worker") from exc
        if process.stdin is None or process.stdout is None:
            process.kill()
            raise RuntimeError("agent worker pipes were not created")
        self._process = process
        self.startup_seconds = time.monotonic() - started
        self._reader = threading.Thread(
            target=self._read_stdout, args=(process.stdout,),
            name="awia-e0-agent-stdout", daemon=True,
        )
        self._reader.start()

    def _queue_reader_item(self, item: bytes | BaseException | None) -> bool:
        # A malicious worker can fill the one-item handoff queue and then block
        # this reader thread. Make the handoff cancellable so termination does
        # not leave a daemon thread parked forever in Queue.put().
        while not self._reader_stop.is_set():
            try:
                self._stdout_queue.put(item, timeout=0.05)
                return True
            except queue.Full:
                continue
        return False

    def _read_stdout(self, stream) -> None:
        try:
            while not self._reader_stop.is_set():
                line = stream.readline(MAX_LINE_BYTES + 1)
                if line == b"":
                    self._queue_reader_item(None)
                    return
                if len(line) > MAX_LINE_BYTES:
                    self._queue_reader_item(ProtocolError("agent response exceeds maximum line size"))
                    return
                if not self._queue_reader_item(line):
                    return
        except BaseException as exc:  # communicate reader failure to the supervisor
            self._queue_reader_item(exc)

    def _terminate(self) -> None:
        self._reader_stop.set()
        process = self._process
        if process is None:
            return
        # The group can outlive its leader (for example, a worker may spawn a
        # child and then exit). On POSIX, always signal the group even when
        # poll() says the direct worker has already terminated.
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGKILL)
            elif process.poll() is None:
                process.kill()
        except ProcessLookupError:
            pass
        except OSError:
            # Fall back to killing the direct child if group signalling fails.
            try:
                process.kill()
            except OSError:
                pass
        if process.poll() is None:
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass

    def _send(self, *, episode_id: str, sequence: int, kind: str,
              payload: dict) -> int:
        process = self._process
        if process is None or process.poll() is not None or process.stdin is None:
            raise ProtocolError("agent worker is not running")
        encoded = encode_line(
            episode_id=episode_id, sequence=sequence, kind=kind,
            payload=payload, direction="evaluator_to_agent",
        )
        # Pipe writes are blocking on some platforms. Run the bounded write in
        # a daemon thread and impose the same wall-clock deadline as action
        # reads. If the worker stops consuming input, kill it so the blocked
        # kernel pipe write is released; never wait indefinitely for flush().
        completed = threading.Event()
        write_error: list[BaseException] = []

        def write_message() -> None:
            try:
                # Raw unbuffered pipe writes may be partial. Keep writing until
                # the complete framed record is committed or the outer deadline
                # kills a non-reading worker.
                offset = 0
                while offset < len(encoded):
                    written = process.stdin.write(encoded[offset:])
                    if written is None or written <= 0:
                        raise OSError("short write to agent worker input pipe")
                    offset += written
                process.stdin.flush()
            except BaseException as exc:
                write_error.append(exc)
            finally:
                completed.set()

        writer = threading.Thread(
            target=write_message, name="awia-e0-agent-stdin", daemon=True,
        )
        writer.start()
        writer.join(self.timeout_seconds)
        if writer.is_alive():
            self._terminate()
            writer.join(1.0)
            raise TimeoutError("agent worker input write timed out")
        if write_error:
            exc = write_error[0]
            if isinstance(exc, (BrokenPipeError, OSError, ValueError)):
                raise ProtocolError("agent worker closed its input stream") from exc
            raise ProtocolError("agent worker input writer failed") from exc
        return len(encoded)

    def _receive_action(self, *, episode_id: str, sequence: int,
                        request_token: str) -> tuple[dict, int, float]:
        started = time.monotonic()
        deadline = started + self.timeout_seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self._terminate()
                raise TimeoutError("agent worker response timed out")
            try:
                # Do not rely on stdout EOF to detect worker exit: a descendant
                # may inherit the pipe and keep it open after the worker leader
                # exits. Poll the leader between short queue waits so that the
                # process group can be cleaned up immediately in that case.
                item = self._stdout_queue.get(timeout=min(0.05, remaining))
                break
            except queue.Empty:
                process = self._process
                if process is not None and process.poll() is not None:
                    self._terminate()
                    raise ProtocolError("agent worker exited without an action")
        waited = time.monotonic() - started
        if item is None:
            raise ProtocolError("agent worker exited without an action")
        if isinstance(item, ProtocolError):
            # Preserve protocol violations raised by the bounded reader (for
            # example, an oversized line) so callers can distinguish them
            # from unexpected I/O/thread failures.
            raise item
        if isinstance(item, BaseException):
            raise ProtocolError("agent worker output reader failed") from item
        if not item.endswith(b"\n"):
            raise ProtocolError("agent worker response is not newline-terminated")
        message = decode_line(
            item, expected_episode_id=episode_id, expected_sequence=sequence,
            direction="agent_to_evaluator",
        )
        if message["kind"] != "action":
            raise ProtocolError("agent worker may only return action messages")
        if message["payload"]["request_token"] != request_token:
            raise ProtocolError("agent response does not match the current observation request")
        return message["payload"], len(item), waited

    @staticmethod
    def _observation_payload(view: AgentView, request_token: str) -> dict:
        return {
            "request_token": request_token,
            "observation": view.observation,
            "probe_result": view.probe_result,
            "feedback": [E0ProcessSupervisor._feedback_payload(item)
                         for item in view.feedback],
            "step": view.step,
            "remaining_steps": view.remaining_steps,
            "remaining_interaction_budget": view.remaining_interaction_budget,
        }

    @staticmethod
    def _feedback_payload(item: Feedback) -> dict:
        return {
            "action_id": item.action_id,
            "reward": item.reward,
            "generated_at": item.generated_at,
            "scheduled_due_at": item.scheduled_due_at,
            "actual_delivered_at": item.actual_delivered_at,
            "terminal_drain_delay": item.terminal_drain_delay,
        }

    @staticmethod
    def _action_from_payload(payload: dict):
        action_type = payload["type"]
        if action_type == "task":
            return TaskAction(payload["action"])
        if action_type == "probe":
            return ProbeAction(payload["channel"])
        if action_type == "intervene":
            return InterveneAction(payload["action"], payload["value"])
        raise ProtocolError("unsupported agent action")

    def run_episode(self, environment: E0Environment) -> E0ProcessEpisodeResult:
        if not isinstance(environment, E0Environment):
            raise TypeError("environment must be an E0Environment")
        if self._episode_active:
            raise RuntimeError("an episode is already active")
        self.start()
        process = self._process
        if process is None or process.poll() is not None:
            raise RuntimeError("agent worker is not running")

        episode_id = secrets.token_urlsafe(24)
        inbound_sequence = 0
        outbound_sequence = 0
        actions = feedback_events = bytes_to_agent = bytes_from_agent = 0
        action_wait_seconds = 0.0
        started = time.monotonic()
        self._episode_active = True
        try:
            view = environment.reset()
            request_token = secrets.token_urlsafe(24)
            bytes_to_agent += self._send(
                episode_id=episode_id, sequence=inbound_sequence,
                kind="observation", payload=self._observation_payload(view, request_token),
            )
            inbound_sequence += 1

            while True:
                action_payload, received_bytes, waited = self._receive_action(
                    episode_id=episode_id, sequence=outbound_sequence,
                    request_token=request_token,
                )
                bytes_from_agent += received_bytes
                action_wait_seconds += waited
                outbound_sequence += 1
                try:
                    action = self._action_from_payload(action_payload)
                    view = environment.step(action)
                except (TypeError, ValueError, IndexError) as exc:
                    self._terminate()
                    raise ProtocolError("agent supplied an invalid or out-of-range action") from exc
                actions += 1

                if environment.done:
                    terminal_payload = {
                        "reason": environment.terminal_reason or "terminated",
                        "step": view.step,
                        "remaining_steps": view.remaining_steps,
                        "remaining_interaction_budget": view.remaining_interaction_budget,
                    }
                    bytes_to_agent += self._send(
                        episode_id=episode_id, sequence=inbound_sequence,
                        kind="terminal", payload=terminal_payload,
                    )
                    inbound_sequence += 1
                    # Include feedback due on the terminal action and then drain
                    # the evaluator's pending queue. Preserve logical due ordering.
                    pending = list(view.feedback) + list(environment.finalize())
                    pending.sort(key=lambda item: (item.scheduled_due_at, item.action_id))
                    feedback_events += len(pending)
                    for item in pending:
                        bytes_to_agent += self._send(
                            episode_id=episode_id, sequence=inbound_sequence,
                            kind="feedback", payload=self._feedback_payload(item),
                        )
                        inbound_sequence += 1
                    return E0ProcessEpisodeResult(
                        episode_id=episode_id,
                        terminal_reason=environment.terminal_reason or "terminated",
                        steps=view.step,
                        actions=actions,
                        feedback_events=feedback_events,
                        bytes_to_agent=bytes_to_agent,
                        bytes_from_agent=bytes_from_agent,
                        action_wait_seconds=action_wait_seconds,
                        wall_seconds=time.monotonic() - started,
                    )

                feedback_events += len(view.feedback)
                request_token = secrets.token_urlsafe(24)
                bytes_to_agent += self._send(
                    episode_id=episode_id, sequence=inbound_sequence,
                    kind="observation", payload=self._observation_payload(view, request_token),
                )
                inbound_sequence += 1
        except BaseException:
            self._terminate()
            raise
        finally:
            self._episode_active = False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        # Stop queue handoffs even when the child already exited or the
        # platform lacks POSIX process-group signalling.
        self._reader_stop.set()
        process = self._process
        if process is not None:
            if process.stdin is not None:
                try:
                    process.stdin.close()
                except OSError:
                    pass
            if process.poll() is None:
                try:
                    process.wait(timeout=min(self.timeout_seconds, 1.0))
                except subprocess.TimeoutExpired:
                    self._terminate()
            # Even a cleanly exiting worker leader may leave descendants
            # in its process group. Re-signal the POSIX group during close.
            if os.name == "posix":
                self._terminate()
            if process.stdout is not None:
                try:
                    process.stdout.close()
                except OSError:
                    pass
            if self._reader is not None:
                self._reader.join(timeout=1.0)

    def __enter__(self) -> "E0ProcessSupervisor":
        self.start()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
