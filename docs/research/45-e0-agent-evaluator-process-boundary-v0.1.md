# E0 Agent/Evaluator Process Boundary — Implementation Contract V0.1

Date: 2026-12-20  
Status: partial process-boundary prototype; not an OS sandbox or security certification.  
Scope: minimal deterministic E0 runtime and future AWIA agent workers.

## 1. Why this boundary is required

The current `E0Environment` is a single-process prototype. Its public rule reference, schedule reference, evaluator methods, and private Python attributes mean that `AgentView` is only a data-shape convention. It does not prevent an agent running in the same interpreter from inspecting evaluator state.

The next implementation must ensure that the agent process never receives an `E0Environment`, `E0Rule`, schedule, manifest, seed, evaluator record, or oracle object. Do not treat underscore-prefixed attributes, frozen dataclasses, or a wrapper object as a security boundary.

## 2. Minimal topology

- **Evaluator host process:** owns the E0 environment, all hidden state, random generators, schedules, reward queues, hidden split metadata, and audit records.
- **Agent worker process:** owns only the agent implementation and its persistent learning state. It receives serialized public messages and returns serialized actions.
- **Transport:** stdin/stdout JSON Lines, UTF-8, one complete JSON object per line. The evaluator owns the process pipes. No Python object, pickle, shared-memory handle, or direct function reference crosses the boundary.

The first implementation is a process-isolation prototype against ordinary Python object introspection. It is not an adversarial sandbox. Network, filesystem, environment, process, CPU, memory, and system-call restrictions require a separately specified OS/container sandbox.

## 3. Wire protocol

Sequence numbers are independent per direction. Evaluator-to-agent messages start at zero for each episode and increase by one; agent-to-evaluator action messages also start at zero and increase by one. The episode token scopes both counters. This avoids requiring an action reply for terminal or feedback messages.

Every message has exactly these envelope fields:

```json
{
  "protocol": "awia-e0-jsonl-v1",
  "episode_id": "opaque-episode-token",
  "sequence": 0,
  "kind": "observation",
  "payload": {}
}
```

Allowed evaluator-to-agent kinds:

- `observation`: public observation symbol, optional probe result, delivered feedback, remaining decision steps, remaining interaction budget, and public task description only.
- `terminal`: terminal reason and final public resource summary. No new action may be accepted for this episode.
- `feedback`: a feedback event delivered during terminal drain. It may update persistent agent memory, but cannot reopen the episode or permit another action.

Allowed agent-to-evaluator kind:

- `action`: one of `task`, `probe`, or `intervene`, with only the fields required by that action type.

No message may include rule tables, latent state, seeds, schedule events, split names, rule hashes, future feedback, evaluator records, actual intervention compliance labels, or oracle outputs.

## 4. Strict validation

The evaluator must reject, before action execution:

1. Unknown or missing envelope fields.
2. Wrong protocol version, episode token, or sequence number.
3. Unknown message kind or action type.
4. Duplicate JSON object keys, invalid UTF-8, non-finite numbers, or malformed JSON.
5. Oversized lines, deeply nested values, or values outside declared integer domains.
6. Extra action fields, stale messages, duplicate actions, and actions after terminal.
7. Invalid action indices and unaffordable actions (the existing E0 runtime remains responsible for the latter).

Use explicit per-kind schemas; do not deserialize arbitrary Python objects. Error responses must be generic and must not include stack traces, local paths, hidden values, rule fingerprints, or evaluator state.

## 5. Lifecycle and persistent learning

A long-lived agent worker may persist across episodes to support cross-episode learning. Each episode receives a fresh opaque token and a monotonically increasing message sequence. The evaluator must never reuse an episode token.

After the decision phase ends, the evaluator sends `terminal`, then sends pending `feedback` messages in their scheduled order. The agent may update persistent memory after each feedback event, but the evaluator rejects all further actions for that episode. This preserves terminal-drain semantics without pretending drain events are new decision steps.

Parallel episodes are not part of the first implementation. Before enabling them, add explicit per-episode routing and tests for cross-episode message contamination.

## 6. Resource and leakage accounting

Record separately:

- agent process startup and wall-clock inference/learning time;
- message count and serialized bytes in each direction;
- timeout, crash, restart, and protocol rejection counts;
- CPU and peak memory when the host can measure them;
- evaluator-side logical feedback delay versus wall-clock delivery latency.

Capture stderr separately from protocol stdout. Do not forward raw stderr or exception traces to the agent. Logs must be reviewed for hidden-value leakage.

## 7. Required negative controls

Before calling the process boundary validated, add workers that deliberately:

- request unknown fields and attempt to enumerate protocol keys;
- emit extra action fields, malformed JSON, duplicate keys, oversized lines, and invalid UTF-8;
- replay stale episode tokens or sequence numbers;
- emit actions after terminal;
- crash, hang, fork child processes, or flood stdout/stderr;
- attempt to read environment variables and local files;
- test whether hidden labels, seeds, latent states, rules, future feedback, or evaluator records appear in any message, exception, or log;
- verify that one episode's messages and persistent state cannot be confused with another episode.

The file-access, network, process, and resource tests must be marked **not applicable / not contained** until an OS-level sandbox is actually configured. A subprocess alone does not pass those tests.

## 8. Implementation order

1. Implement strict JSONL envelope and action validators as pure functions.
2. Add evaluator-side message construction that serializes only an explicit allowlist.
3. Add a minimal worker process with no E0 imports or evaluator references.
4. Add lifecycle tests for terminal drain, stale tokens, malformed messages, crashes, and timeouts.
5. Add OS-level restrictions and side-channel controls only after the process protocol is stable.
6. Re-run the full repository CI on the exact final commit and record the workflow run ID.

## 9. Implementation status (2026-12-20)

A first protocol/worker slice now exists in PR #5:

- `src/awia/e0_protocol.py` validates bounded UTF-8 JSONL records, duplicate keys, exact envelope/payload keys, finite numbers, integer types, nesting depth, message direction, episode tokens, and sequence values.
- `src/awia/e0_worker.py` is an agent-side loop that imports no E0 evaluator module, receives only protocol messages, emits schema-checked actions, and permits feedback after terminal without permitting another action.
- `tests/test_e0_protocol.py` and `tests/test_e0_worker.py` cover protocol rejection cases, terminal drain feedback, episode sequencing, and a subprocess import-boundary smoke test.

A first evaluator-side subprocess supervisor and E0Environment adapter now exist in `src/awia/e0_process.py`. The parent owns the environment, resets it, serializes only AgentView fields, accepts one schema-checked action response per observation, maps that action to the evaluator's action types, and advances the environment. The worker is launched with stdin/stdout pipes, stderr redirected away from the protocol stream, a bounded response-line reader, a response timeout, and a minimal child environment that does not inherit evaluator environment variables. Episode results record message byte counts, action wait time, action count, feedback count, and wall time. Terminal-step feedback and the pending feedback queue are delivered after the terminal message.

This remains a **partial process-boundary prototype**. It is not an OS sandbox: filesystem, network, process creation, CPU, memory, system-call, and descendant-process restrictions are not configured. The protocol binds replies to episode IDs, per-direction sequence numbers, and an unpredictable per-observation request token. The worker echoes the token associated with the observation it just received; the evaluator rejects replies whose token does not match the outstanding observation. This prevents a buffered action for an earlier observation from being accepted as the response to a later observation. Dedicated adversarial tests for unsolicited output, guessed tokens, replay, and timing races are still required before stronger causal-isolation claims. On POSIX, the supervisor starts the worker in a new session/process group and cleanup sends SIGKILL to that process group, covering ordinary descendants that remain in the group. Cleanup still signals the group if the direct worker leader has already exited, because descendants may outlive it. The response reader also polls the direct worker while waiting for an action instead of relying only on stdout EOF: a descendant may inherit the stdout pipe and keep it open after the leader exits. When the leader exits without an action, the supervisor now detects that independently and terminates the remaining process group. Supervisor close also re-signals the group after normal worker shutdown. Dedicated tests cover a sleeping worker that times out, a worker that spawns a descendant and exits before returning an action, and a clean close with a spawned descendant. This is not universal process-tree containment: a descendant can deliberately create a new session/process group, and non-POSIX platforms currently fall back to terminating only the direct child. Crash/restart policy remains outstanding. The stdin write-timeout test covers a worker that never reads; it does not prove containment of descendants or all platform-specific pipe/close races. A bounded stdout-flood test now emits a valid first action followed by a large stream of stale unsolicited actions; the evaluator must reject the first stale response and terminate the worker. The stdout reader's one-item queue handoff is cancellable during shutdown, and the test checks that the reader thread exits after cleanup. This tests one flood/backpressure path, not all pipe scheduling or cross-platform close races.

The supervisor now bounds both directions of pipe I/O. Stdout reads remain line-size bounded and action-response waits are timed. Evaluator-to-worker writes run in a daemon writer thread with a per-message wall-clock deadline. The writer loops until the full framed record is written because raw unbuffered pipe writes may be partial; if the worker stops reading and the pipe write blocks, the supervisor terminates the worker process group on POSIX (direct child elsewhere) and raises a write-timeout error. An adversarial test fills the stdin pipe using valid near-limit terminal messages and checks that the worker is terminated rather than leaving the evaluator blocked. This is a bounded-write mechanism, not a general process-I/O sandbox: OS scheduling, pipe semantics, and descendant processes remain outside its guarantee. The writer thread is joined after termination for a bounded cleanup interval; if an unusual platform fails to release a blocked pipe write after child termination, a daemon thread could remain until process teardown.

The protocol does not yet implement authentication or cryptographic integrity; its episode token and sequence checks protect against stale/misrouted messages inside the trusted parent/child pipe model, not a hostile external transport.

## 10. Gate status

This is a partial implementation, not a security certification. G0/G1 remain blocked. The evaluator-side process supervisor and basic end-to-end lifecycle now exist, and the exact-head CI at commit 4a96f09 passed; however, the newly added bounded-write change still requires its own exact-head CI run. Leakage controls are incomplete, and OS sandboxing, process-tree cleanup, resource limits, stdout/stderr flood controls, and adversarial race coverage remain unimplemented or unverified.
