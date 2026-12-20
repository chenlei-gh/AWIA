# E0 Agent/Evaluator Process Boundary — Implementation Contract V0.1

Date: 2026-12-20  
Status: implementation design; not implemented and not a security certification.  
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

## 9. Gate status

This document is a design contract only. No process boundary, JSONL protocol, malicious-worker test, or sandbox is claimed as implemented. G0/G1 remain blocked until the implementation and negative controls are reviewed on a specific commit.
