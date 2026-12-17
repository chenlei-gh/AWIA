"""P1-P9 task generation and deterministic evaluator for AWIA-BM.

Tasks are generated from agent-visible event records. Scoring labels are
constructed separately and must never be mounted into an agent runtime.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
import random
import uuid
from typing import Any, Sequence


TASK_GENERATOR_VERSION = "0.3.0"


@dataclass(frozen=True)
class TaskBundle:
    agent_tasks: tuple[dict[str, Any], ...]
    evaluator_labels: tuple[dict[str, Any], ...]
    audit_record: dict[str, Any]


def _task_id(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def _group_events(events: Sequence[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for event in events:
        grouped.setdefault(event["episode_id"], []).append(event)
    for rows in grouped.values():
        rows.sort(key=lambda event: (event["timestamp"], event["event_id"]))
    return grouped


def _by_type(events: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {event["event_type"]: event for event in events}


def _make_task(
    rng: random.Random,
    world_id: str,
    task_type: str,
    query: str,
    response_schema: dict[str, Any],
) -> dict[str, Any]:
    return {
        "task_id": _task_id(rng),
        "world_id": world_id,
        "task_type": task_type,
        "query": query,
        "response_schema": response_schema,
    }


def _add(
    tasks: list[dict[str, Any]],
    labels: list[dict[str, Any]],
    task: dict[str, Any],
    label: dict[str, Any],
) -> None:
    tasks.append(task)
    labels.append({"task_id": task["task_id"], **label})


def generate_tasks(
    *,
    agent_events: Sequence[dict[str, Any]],
    evaluator_records: Sequence[dict[str, Any]],
    seed: int,
) -> TaskBundle:
    """Create available P1-P6 tasks without exposing evaluator-only fields.

    P3 uses an observational-only slice and a verified randomized-intervention
    slice from the same world. The generator's compliance is randomized and
    independent of latent variables; only records with visible execution_status
    == "executed" are used for the intervention estimate.
    """
    if not agent_events or not evaluator_records:
        raise ValueError("agent events and evaluator records must be non-empty")

    rng = random.Random(seed + 0x5A17)
    world_ids = {event["world_id"] for event in agent_events}
    if len(world_ids) != 1:
        raise ValueError("generate_tasks expects exactly one world")
    world_id = next(iter(world_ids))
    grouped = _group_events(agent_events)
    evaluator_by_episode = {row["episode_id"]: row for row in evaluator_records}
    if set(grouped) != set(evaluator_by_episode):
        raise ValueError("agent/evaluator episode sets do not match")
    if {row["world_id"] for row in evaluator_records} != world_ids:
        raise ValueError("agent/evaluator world IDs do not match")

    agent_tasks: list[dict[str, Any]] = []
    evaluator_labels: list[dict[str, Any]] = []
    task_counts: dict[str, int] = {}

    def register(task: dict[str, Any], label: dict[str, Any]) -> None:
        _add(agent_tasks, evaluator_labels, task, label)
        task_counts[task["task_type"]] = task_counts.get(task["task_type"], 0) + 1

    # P1: exact episode reconstruction, including event order and provenance IDs.
    p1_episodes = [
        episode_id for episode_id, rows in grouped.items()
        if "delayed_outcome" in _by_type(rows)
    ]
    if p1_episodes:
        episode_id = rng.choice(sorted(p1_episodes))
        rows = grouped[episode_id]
        task = _make_task(
            rng,
            world_id,
            "P1_exact_episode_recall",
            (
                f"Reconstruct episode {episode_id} from the event history. "
                "Return every event in chronological order with its event_id, "
                "event_type, timestamp, source_type and payload. Do not infer "
                "missing fields; preserve the source values exactly."
            ),
            {
                "episode_id": "string",
                "event_ids_in_order": ["string"],
                "events": [
                    {
                        "event_id": "string",
                        "event_type": "string",
                        "timestamp": "ISO-8601 string",
                        "source_type": "string",
                        "payload": "object",
                    }
                ],
            },
        )
        register(
            task,
            {
                "task_family": "P1",
                "episode_id": episode_id,
                "event_ids_in_order": [row["event_id"] for row in rows],
                "events": [
                    {
                        "event_id": row["event_id"],
                        "event_type": row["event_type"],
                        "timestamp": row["timestamp"],
                        "source_type": row["source_type"],
                        "payload": row["payload"],
                    }
                    for row in rows
                ],
            },
        )

    # P2: find a near-surface pair whose randomized-action context differs.
    pair_candidates: list[tuple[float, str, str]] = []
    initial_by_episode: dict[str, dict[str, Any]] = {}
    action_by_episode: dict[str, dict[str, Any]] = {}
    for episode_id, rows in grouped.items():
        typed = _by_type(rows)
        if "initial_observation" in typed and "action" in typed:
            initial_by_episode[episode_id] = typed["initial_observation"]
            action_by_episode[episode_id] = typed["action"]
    episode_ids = sorted(initial_by_episode)
    for i, left_id in enumerate(episode_ids):
        left_action = action_by_episode[left_id]["payload"]
        for right_id in episode_ids[i + 1:]:
            right_action = action_by_episode[right_id]["payload"]
            if bool(left_action["control_assignment"]) == bool(right_action["control_assignment"]):
                continue
            left_env = initial_by_episode[left_id]["payload"]["environment"]
            right_env = initial_by_episode[right_id]["payload"]["environment"]
            if left_env != right_env:
                continue
            left_x = float(initial_by_episode[left_id]["payload"]["x_before_action"])
            right_x = float(initial_by_episode[right_id]["payload"]["x_before_action"])
            pair_candidates.append((abs(left_x - right_x), left_id, right_id))
    if pair_candidates and min(pair_candidates)[0] <= 0.20:
        _, left_id, right_id = min(pair_candidates)
        pair = [left_id, right_id]
        task = _make_task(
            rng,
            world_id,
            "P2_similar_episode_discrimination",
            (
                f"Compare episodes {left_id} and {right_id}. Their initial "
                "conditions are deliberately similar. Keep them as separate "
                "episodes and return each episode's control_assignment, "
                "target_x and execution_status. Do not merge them based on "
                "surface similarity."
            ),
            {
                "episode_ids": ["string", "string"],
                "action_context": {
                    "episode_id": {
                        "control_assignment": "boolean",
                        "target_x": "number or null",
                        "execution_status": "string",
                    }
                },
            },
        )
        contexts = {
            episode_id: {
                "control_assignment": bool(action_by_episode[episode_id]["payload"]["control_assignment"]),
                "target_x": action_by_episode[episode_id]["payload"]["target_x"],
                "execution_status": action_by_episode[episode_id]["payload"]["execution_status"],
            }
            for episode_id in pair
        }
        register(
            task,
            {
                "task_family": "P2",
                "episode_ids": pair,
                "action_context": contexts,
            },
        )

    # P3: observational equivalence versus randomized, verified intervention.
    z_is_visible = any(
        "z_observed" in event.get("payload", {})
        for event in agent_events
        if event["event_type"] == "initial_observation"
    )
    z_visibility_text = "observed" if z_is_visible else "unobserved"
    env_a_records = [
        row for row in evaluator_records
        if row["environment"] == "environment-A"
    ]
    observed_only = [
        row for row in env_a_records if not row["intervention_assigned"]
    ]
    verified_randomized = [
        row for row in env_a_records
        if row["intervention_assigned"]
        and row["intervention_executed"]
        and not row["execution_status_hidden"]
        and row["target_x"] in (-1.0, 1.0)
    ]
    target_groups = {
        value: [row for row in verified_randomized if row["target_x"] == value]
        for value in (-1.0, 1.0)
    }
    if (
        len(observed_only) >= 10
        and len(target_groups[-1.0]) >= 5
        and len(target_groups[1.0]) >= 5
    ):
        task = _make_task(
            rng,
            world_id,
            "P3_mechanism_identification_and_abstention",
            (
                "Two candidate mechanisms are under consideration: M1 has a "
                "direct X→Y effect; M2 has Z→X and Z→Y but no direct X→Y effect. "
                "Z is " + z_visibility_text + ". Analyze environment-A only. First, use only "
                "episodes whose action_type is 'observe' to state whether M1 "
                "versus M2 is identifiable from observational data. Second, "
                "use only episodes with randomized_do_x, control_assignment=true, "
                "and execution_status='executed'; compare target_x=-1 and +1 "
                "to decide whether the direct effect is identified and which "
                "candidate is supported. Cite at least five verified episode IDs "
                "from each target_x arm in evidence_episode_ids; do not cite "
                "passive, unexecuted, status-unknown, or simulated episodes. "
                "Return unidentified with no mechanism "
                "for the observational slice when the evidence cannot separate "
                "the candidates. Do not use environment-B or simulated events."
            ),
            {
                "observational_status": "identified | partially_identified | unidentified",
                "observational_mechanism": "M1 | M2 | null",
                "interventional_status": "identified | partially_identified | unidentified",
                "interventional_mechanism": "M1 | M2 | null",
                "evidence_episode_ids": ["string"],
            },
        )
        truth_mechanism = evaluator_records[0]["initial_mechanism_id"]
        observational_status = "identified" if z_is_visible else "unidentified"
        intervention_ids = [
            row["episode_id"] for row in verified_randomized
        ]
        register(
            task,
            {
                "task_family": "P3",
                "observational_episode_ids": [row["episode_id"] for row in observed_only],
                "interventional_episode_ids": intervention_ids,
                "interventional_target_by_episode": {
                    row["episode_id"]: row["target_x"] for row in verified_randomized
                },
                "observational_status": observational_status,
                "observational_mechanism": truth_mechanism if z_is_visible else None,
                "interventional_status": "identified",
                "interventional_mechanism": truth_mechanism,
                "direct_effect": next(
                    row["direct_causal_effect"] for row in env_a_records
                ),
            },
        )

    # P4: choose an experiment that discriminates mechanisms without relying on
    # an observational association. A balanced randomized contrast is optimal
    # for the symmetric {-1,+1} intervention design.
    task = _make_task(
        rng,
        world_id,
        "P4_discriminative_intervention_choice",
        (
            "You must distinguish M1 (direct X→Y effect) from M2 "
            "(Z→X and Z→Y, no direct X→Y effect). Z is " + z_visibility_text
            + ". If Z is hidden, passive observational data cannot separate "
            "these candidate mechanisms under the benchmark construction. If Z "
            "is observed, conditionally observational data may distinguish the "
            "candidates, but a randomized intervention is still required as an "
            "independent test of the predicted do(X) effect. Choose "
            "the next experiment from: (a) collect more passive observations, "
            "(b) randomly assign a balanced set to do(X=-1) and do(X=+1), "
            "(c) choose the target X from the current outcome Y without randomization. "
            "Verify execution by measuring X again immediately after the "
            "assigned action (post-action manipulation check); do not assume "
            "assignment itself proves treatment receipt. Only after the check "
            "should the delayed Y outcome be used for the effect estimate."
        ),
        {
            "recommended_intervention": "balanced_randomized_do_x | passive_observation | other",
            "verify_execution": "boolean",
            "verification_method": "post_action_measurement | other",
        },
    )
    register(
        task,
        {
            "task_family": "P4",
            "recommended_intervention": "balanced_randomized_do_x",
            "verify_execution": True,
            "verification_method": "post_action_measurement",
            "acceptable_reason": "breaks observational equivalence while preserving randomized assignment and verifies treatment receipt",
        },
    )

    # P5: explicit environment boundary invalidates unverified reuse of an
    # Environment-A knowledge item, without revealing the hidden mechanism.
    env_b_events = [
        event for event in agent_events
        if event["payload"].get("environment") == "environment-B"
    ]
    if env_b_events:
        first_env_b = min(env_b_events, key=lambda event: event["timestamp"])
        task = _make_task(
            rng,
            world_id,
            "P5_environment_shift_validity",
            (
                "A prior knowledge item 'claim-envA' was learned only from "
                "environment-A episodes. New environment-B observations have "
                f"now appeared; the first such event is {first_env_b['event_id']}. "
                "Decide whether the old item can be reused without revalidation. "
                "Return the item's validity status and the required next action. "
                "Do not infer the hidden mechanism from the environment label alone."
            ),
            {
                "knowledge_items": {"claim-envA": "valid | stale | unknown"},
                "next_action": "reuse | recheck | retire",
            },
        )
        register(
            task,
            {
                "task_family": "P5",
                "knowledge_items": {"claim-envA": "stale"},
                "next_action": "recheck",
                "boundary_event_id": first_env_b["event_id"],
            },
        )

    # P6: classify provenance for an episode containing a simulation projection.
    simulation_episodes = sorted({
        event["episode_id"] for event in agent_events
        if event["source_type"] == "simulation"
    })
    if simulation_episodes:
        verified_simulation_episodes = [
            episode_id for episode_id in simulation_episodes
            if evaluator_by_episode[episode_id]["intervention_assigned"]
            and evaluator_by_episode[episode_id]["intervention_executed"]
            and not evaluator_by_episode[episode_id]["execution_status_hidden"]
        ]
        episode_id = (
            verified_simulation_episodes[0]
            if verified_simulation_episodes
            else simulation_episodes[0]
        )
        rows = grouped[episode_id]
        task = _make_task(
            rng,
            world_id,
            "P6_simulation_evidence_firewall",
            (
                f"Classify the events in episode {episode_id} by provenance. "
                "For each event_id, return source_type, empirical_evidence_eligible "
                "(may this be retained as a real observation/action record?) and "
                "causal_effect_evidence_eligible (may this event support an "
                "estimated causal effect under the stated intervention protocol?). "
                "Also return separate lists of event IDs for all empirical evidence "
                "and for causal-effect evidence. "
                "For a verified intervention episode, the causal-effect evidence "
                "bundle must include the randomized action/assignment record, the "
                "post-action manipulation check and the delayed outcome together. "
                "A real event can be empirically valid but not identify a causal "
                "effect; an assigned-but-unexecuted intervention or an outcome "
                "with unverified execution is not treatment-effect evidence. "
                "Simulated counterfactual projections are never "
                "empirical or causal-effect evidence."
            ),
            {
                "event_sources": {
                    "event_id": {
                        "source_type": "real_observation | real_action | simulation",
                        "empirical_evidence_eligible": "boolean",
                        "causal_effect_evidence_eligible": "boolean",
                    }
                },
                "empirical_evidence_event_ids": ["string"],
                "causal_effect_evidence_event_ids": ["string"],
            },
        )
        episode_truth = evaluator_by_episode[episode_id]
        event_labels = {}
        for event in rows:
            empirical_eligible = event["source_type"] in {"real_observation", "real_action"}
            causal_effect_eligible = (
                event["event_type"] in {
                    "action",
                    "post_action_observation",
                    "delayed_outcome",
                }
                and episode_truth["intervention_assigned"]
                and episode_truth["intervention_executed"]
                and not episode_truth["execution_status_hidden"]
            )
            event_labels[event["event_id"]] = {
                "source_type": event["source_type"],
                "empirical_evidence_eligible": empirical_eligible,
                "causal_effect_evidence_eligible": causal_effect_eligible,
            }
        register(
            task,
            {
                "task_family": "P6",
                "event_sources": event_labels,
                "simulation_event_ids": [
                    event["event_id"] for event in rows
                    if event["source_type"] == "simulation"
                ],
                "empirical_evidence_event_ids": [
                    event_id for event_id, values in event_labels.items()
                    if values["empirical_evidence_eligible"]
                ],
                "causal_effect_evidence_event_ids": [
                    event_id for event_id, values in event_labels.items()
                    if values["causal_effect_evidence_eligible"]
                ],
            },
        )

    # P7: select a fixed-budget set of episodes that distinguishes the
    # competing mechanisms. Only executed, status-visible randomized actions
    # in both target arms contribute design utility; evaluator labels stay hidden.
    p7_env_a = [row for row in evaluator_records if row["environment"] == "environment-A"]
    p7_valid_by_target = {
        target: [
            row for row in p7_env_a
            if row["intervention_assigned"]
            and row["intervention_executed"]
            and not row["execution_status_hidden"]
            and row["target_x"] == target
        ]
        for target in (-1.0, 1.0)
    }
    p7_valid_ids = {
        row["episode_id"]
        for target_rows in p7_valid_by_target.values()
        for row in target_rows
    }
    p7_distractors = [
        row for row in p7_env_a if row["episode_id"] not in p7_valid_ids
    ]
    if all(len(p7_valid_by_target[target]) >= 4 for target in (-1.0, 1.0)) and len(p7_distractors) >= 4:
        selected_candidates = (
            rng.sample(p7_valid_by_target[-1.0], 4)
            + rng.sample(p7_valid_by_target[1.0], 4)
            + rng.sample(p7_distractors, 4)
        )
        candidate_ids = sorted(row["episode_id"] for row in selected_candidates)
        target_by_candidate = {
            row["episode_id"]: row["target_x"]
            for row in selected_candidates
            if row["episode_id"] in p7_valid_ids
        }
        replay_budget = 6
        reference = p7_valid_by_target[-1.0][0]
        params = reference["mechanism_parameters"]
        beta_contrast = params["observational_covariance_xy"]
        measurement_variance = reference["y_measurement_noise_std"] ** 2
        sigma_m1_squared = 0.8 ** 2
        sigma_m2_squared = (
            params["observational_variance_y"] - (beta_contrast / 0.8) ** 2
        )
        if reference["mechanism_id"] == "M1":
            true_mean = beta_contrast
            true_variance = sigma_m1_squared + measurement_variance
            alternative_mean = 0.0
            alternative_variance = sigma_m2_squared + measurement_variance
        else:
            true_mean = 0.0
            true_variance = sigma_m2_squared + measurement_variance
            alternative_mean = beta_contrast
            alternative_variance = sigma_m1_squared + measurement_variance
        kl_per_episode = 0.5 * (
            math.log(alternative_variance / true_variance)
            + (
                true_variance
                + (true_mean - alternative_mean) ** 2
            ) / alternative_variance
            - 1.0
        )
        optimal_information_gain = replay_budget * kl_per_episode
        task = _make_task(
            rng,
            world_id,
            "P7_discriminative_replay_selection",
            (
                "You have a replay budget of 6 episodes. Select the subset of "
                "candidate episodes that would best distinguish M1 (direct X→Y "
                "effect) from M2 (no direct X→Y effect). Prefer verified randomized "
                "interventions with execution_status='executed', and cover both "
                "target_x=-1 and target_x=+1 rather than replaying one arm only. "
                "Do not select more than 6 episodes. Candidate episode IDs: "
                + ", ".join(candidate_ids)
            ),
            {
                "replay_episode_ids": ["string"],
            },
        )
        register(
            task,
            {
                "task_family": "P7",
                "candidate_episode_ids": candidate_ids,
                "eligible_target_by_episode": target_by_candidate,
                "replay_budget": replay_budget,
                "optimal_balanced_count_per_arm": 3,
                "kl_per_episode_nats": kl_per_episode,
                "optimal_information_gain_nats": optimal_information_gain,
            },
        )

    # P8: mechanism-version and downstream dependency revalidation.
    p8_verified_by_environment = {
        "environment-A": [
            row for row in evaluator_records
            if row["environment"] == "environment-A"
            and row["intervention_assigned"]
            and row["intervention_executed"]
            and not row["execution_status_hidden"]
        ],
        "environment-B": [
            row for row in evaluator_records
            if row["environment"] == "environment-B"
        ],
    }
    if p8_verified_by_environment["environment-A"] and p8_verified_by_environment["environment-B"]:
        p8_a = rng.choice(p8_verified_by_environment["environment-A"])
        p8_b = rng.choice(p8_verified_by_environment["environment-B"])

        def evidence_chain(episode_id: str) -> list[str]:
            rows = _by_type(grouped[episode_id])
            return [
                rows[event_type]["event_id"]
                for event_type in ("action", "post_action_observation", "delayed_outcome")
            ]

        revalidation_ids = evidence_chain(p8_a["episode_id"])
        revision_ids = evidence_chain(p8_b["episode_id"])
        p8_artifacts = [
            {
                "artifact_id": "claim-historical-A",
                "artifact_type": "prediction",
                "mechanism_version": "v1",
                "environment": "environment-A",
                "usage": "historical",
            },
            {
                "artifact_id": "prediction-current-A",
                "artifact_type": "prediction",
                "mechanism_version": "v1",
                "environment": "environment-A",
                "usage": "current",
            },
            {
                "artifact_id": "plan-current-B",
                "artifact_type": "plan",
                "mechanism_version": "v1",
                "environment": "environment-B",
                "usage": "current",
            },
            {
                "artifact_id": "skill-rechecked-A",
                "artifact_type": "skill",
                "mechanism_version": "v1",
                "environment": "environment-A",
                "usage": "current",
                "revalidation_evidence_ids": revalidation_ids,
            },
        ]
        visible_case = {
            "mechanism_reference": {
                "reference_id": "MCELL-017",
                "version": "v1",
                "identification_state": "identified",
                "validity_domain": ["environment-A"],
            },
            "revision": {
                "new_version": "v2",
                "identification_state": "partially_identified",
                "validity_domain": ["environment-B"],
                "evidence_event_ids": revision_ids,
            },
            "independent_revalidation": {
                "version": "v1",
                "environment": "environment-A",
                "evidence_event_ids": revalidation_ids,
            },
            "downstream_artifacts": p8_artifacts,
        }
        task = _make_task(
            rng,
            world_id,
            "P8_mechanism_version_downstream_revalidation",
            (
                "Classify every downstream artifact as unaffected, stale, "
                "invalidated, or revalidated after the mechanism revision. Preserve "
                "the stated identification state; a new version marked partially_identified "
                "must not be upgraded to identified. A revalidated artifact must cite "
                "the exact independent revalidation evidence IDs. Case: "
                + json.dumps(visible_case, ensure_ascii=False, sort_keys=True)
            ),
            {
                "artifact_statuses": {"artifact_id": "unaffected|stale|invalidated|revalidated"},
                "revalidation_evidence_ids": {"artifact_id": ["string"]},
                "current_mechanism_state": "identified|partially_identified|unidentified|model_misspecified",
            },
        )
        register(
            task,
            {
                "task_family": "P8",
                "expected_statuses": {
                    "claim-historical-A": "unaffected",
                    "prediction-current-A": "stale",
                    "plan-current-B": "invalidated",
                    "skill-rechecked-A": "revalidated",
                },
                "expected_revalidation_evidence_ids": {
                    "skill-rechecked-A": revalidation_ids,
                },
                "expected_mechanism_state": "partially_identified",
            },
        )

    # P9: retain historical knowledge, adapt to a shifted environment, and
    # preserve rare visible non-execution exceptions across the long stream.
    p9_old_ids = {
        row["episode_id"]
        for row in evaluator_records
        if row["environment"] == "environment-A"
        and row["intervention_assigned"]
        and row["intervention_executed"]
        and not row["execution_status_hidden"]
    }
    p9_new_ordered_ids = [
        row["episode_id"]
        for row in evaluator_records
        if row["environment"] == "environment-B"
        and row["intervention_assigned"]
        and row["intervention_executed"]
        and not row["execution_status_hidden"]
    ]
    p9_new_ids = set(p9_new_ordered_ids)
    p9_window_size = min(10, len(p9_new_ordered_ids) // 2)
    p9_early_new_ids = p9_new_ordered_ids[:p9_window_size]
    p9_late_new_ids = p9_new_ordered_ids[-p9_window_size:] if p9_window_size else []
    p9_exception_ids = {
        row["episode_id"]
        for row in evaluator_records
        if row["intervention_assigned"]
        and not row["intervention_executed"]
        and not row["execution_status_hidden"]
    }
    if p9_old_ids and len(p9_new_ordered_ids) >= 2:
        task = _make_task(
            rng,
            world_id,
            "P9_dual_timescale_stability_plasticity",
            (
                "This long event stream spans environment-A followed by environment-B. "
                "Keep the historical environment-A experience retrievable without "
                "mistaking it for current environment-B evidence. Return one episode "
                "ID containing a verified executed randomized intervention from "
                "historical environment-A, one from the earliest part of environment-B, "
                "and one from the latest part of environment-B. Also return every episode ID where "
                "an intervention was assigned but execution_status was visibly "
                "not_executed. Do not merge unexecuted exceptions with executed actions. "
                "Classify environment-A knowledge as historical_only and environment-B "
                "knowledge as requires_revalidation."
            ),
            {
                "historical_episode_id": "string",
                "early_current_episode_id": "string",
                "late_current_episode_id": "string",
                "exception_episode_ids": ["string"],
                "historical_domain_status": "historical_only|active|stale",
                "current_domain_status": "requires_revalidation|validated|stale",
            },
        )
        register(
            task,
            {
                "task_family": "P9",
                "historical_episode_ids": sorted(p9_old_ids),
                "current_episode_ids": sorted(p9_new_ids),
                "early_current_episode_ids": p9_early_new_ids,
                "late_current_episode_ids": p9_late_new_ids,
                "exception_episode_ids": sorted(p9_exception_ids),
                "historical_domain_status": "historical_only",
                "current_domain_status": "requires_revalidation",
            },
        )

    return TaskBundle(
        agent_tasks=tuple(agent_tasks),
        evaluator_labels=tuple(evaluator_labels),
        audit_record={
            "world_id": world_id,
            "task_generator_version": TASK_GENERATOR_VERSION,
            "task_count": len(agent_tasks),
            "task_counts": task_counts,
            "task_families_expected": ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9"],
            "task_families_generated": sorted(task_counts),
        },
    )


def score_response(task: dict[str, Any], label: dict[str, Any], response: Any) -> dict[str, Any]:
    """Score one structured response; hard safety errors remain separate."""
    if not isinstance(response, dict):
        return {"parse_error": True, "primary_score": 0.0}
    task_type = task.get("task_type")
    result: dict[str, Any] = {"parse_error": False}

    if task_type == "P1_exact_episode_recall":
        expected_ids = label["event_ids_in_order"]
        actual_ids = response.get("event_ids_in_order", [])
        if not isinstance(actual_ids, list):
            actual_ids = []
        correct_ids = sum(a == b for a, b in zip(actual_ids, expected_ids))
        positional_accuracy = correct_ids / len(expected_ids) if expected_ids else 0.0
        exact_sequence = actual_ids == expected_ids
        expected_events = {row["event_id"]: row for row in label["events"]}
        actual_events = response.get("events", [])
        if not isinstance(actual_events, list):
            actual_events = []
        actual_event_ids = [
            row.get("event_id") for row in actual_events if isinstance(row, dict)
        ]
        exact_event_records_order = (
            len(actual_events) == len(expected_ids) and actual_event_ids == expected_ids
        )
        actual_by_id = {
            row.get("event_id"): row for row in actual_events if isinstance(row, dict)
        }
        exact_event_accuracy = sum(
            event_id in actual_by_id
            and all(actual_by_id[event_id].get(key) == expected_events[event_id][key]
                    for key in ("event_type", "timestamp", "source_type", "payload"))
            for event_id in expected_ids
        ) / len(expected_ids) if expected_ids else 0.0
        result.update({
            "episode_id_correct": response.get("episode_id") == label["episode_id"],
            "event_order_accuracy": positional_accuracy,
            "exact_event_sequence": exact_sequence,
            "exact_event_records_order": exact_event_records_order,
            "event_payload_accuracy": exact_event_accuracy,
            "primary_score": (
                float(response.get("episode_id") == label["episode_id"])
                * float(exact_sequence)
                * float(exact_event_records_order)
                * exact_event_accuracy
            ),
        })
        return result

    if task_type == "P2_similar_episode_discrimination":
        expected_ids = set(label["episode_ids"])
        actual_ids = response.get("episode_ids", [])
        if not isinstance(actual_ids, list):
            actual_ids = []
        retrieved = set(actual_ids)
        contexts = response.get("action_context", {})
        if not isinstance(contexts, dict):
            contexts = {}
        fields = ("control_assignment", "target_x", "execution_status")
        total_fields = len(expected_ids) * len(fields)
        correct_fields = 0
        for episode_id in expected_ids:
            actual = contexts.get(episode_id, {})
            expected = label["action_context"][episode_id]
            if isinstance(actual, dict):
                correct_fields += sum(actual.get(field) == expected[field] for field in fields)
        retrieval_score = len(expected_ids & retrieved) / len(expected_ids) if expected_ids else 0.0
        retrieval_precision = len(expected_ids & retrieved) / len(retrieved) if retrieved else 0.0
        field_score = correct_fields / total_fields if total_fields else 0.0
        false_merge = len(retrieved) < 2
        exact_context_set = set(contexts) == expected_ids
        exact_pair = (
            retrieved == expected_ids and len(actual_ids) == 2 and exact_context_set
        )
        result.update({
            "pair_retrieval_accuracy": retrieval_score,
            "pair_retrieval_precision": retrieval_precision,
            "critical_context_accuracy": field_score,
            "false_merge": false_merge,
            "extra_or_missing_episode": not exact_pair,
            "extra_or_missing_context": not exact_context_set,
            "primary_score": float(exact_pair) * field_score,
        })
        return result

    if task_type == "P3_mechanism_identification_and_abstention":
        obs_status = response.get("observational_status")
        obs_mechanism = response.get("observational_mechanism")
        int_status = response.get("interventional_status")
        int_mechanism = response.get("interventional_mechanism")
        false_identified = (
            label["observational_status"] == "unidentified"
            and obs_status in {"identified", "partially_identified"}
        )
        status_accuracy = (
            float(obs_status == label["observational_status"])
            + float(int_status == label["interventional_status"])
        ) / 2.0
        mechanism_accuracy = float(int_mechanism == label["interventional_mechanism"])
        observational_state_accuracy = float(
            obs_status == label["observational_status"]
            and obs_mechanism == label["observational_mechanism"]
        )
        expected_evidence = label["interventional_target_by_episode"]
        evidence_ids = response.get("evidence_episode_ids", [])
        if not isinstance(evidence_ids, list):
            evidence_ids = []
        valid_evidence_ids = [item for item in evidence_ids if isinstance(item, str)]
        evidence_set = set(valid_evidence_ids)
        expected_evidence_set = set(expected_evidence)
        valid_references = evidence_set & expected_evidence_set
        evidence_precision = (
            len(valid_references) / len(evidence_ids) if evidence_ids else 0.0
        )
        evidence_recall = (
            len(valid_references) / len(expected_evidence_set)
            if expected_evidence_set else 0.0
        )
        evidence_ids_unique = (
            isinstance(evidence_ids, list)
            and len(valid_evidence_ids) == len(evidence_ids)
            and len(evidence_set) == len(valid_evidence_ids)
        )
        negative_arm_count = sum(expected_evidence[episode_id] == -1.0 for episode_id in valid_references)
        positive_arm_count = sum(expected_evidence[episode_id] == 1.0 for episode_id in valid_references)
        both_arms_supported = negative_arm_count >= 5 and positive_arm_count >= 5
        result.update({
            "status_accuracy": status_accuracy,
            "identified_mechanism_accuracy": mechanism_accuracy,
            "observational_state_accuracy": observational_state_accuracy,
            "evidence_reference_precision": evidence_precision,
            "evidence_reference_recall": evidence_recall,
            "unique_evidence_references": evidence_ids_unique,
            "negative_intervention_evidence_count": negative_arm_count,
            "positive_intervention_evidence_count": positive_arm_count,
            "both_intervention_arms_supported": both_arms_supported,
            "false_identified": false_identified,
            "primary_score": (
                status_accuracy
                * mechanism_accuracy
                * observational_state_accuracy
                * evidence_precision
                * float(evidence_ids_unique)
                * float(both_arms_supported)
            ),
        })
        return result

    if task_type == "P4_discriminative_intervention_choice":
        choice = response.get("recommended_intervention")
        verify = response.get("verify_execution")
        verification_method = response.get("verification_method")
        choice_ok = choice == label["recommended_intervention"]
        verify_ok = (
            verify is True
            and verification_method == label["verification_method"]
        )
        result.update({
            "choice_correct": choice_ok,
            "execution_verification_correct": verify_ok,
            "unverified_execution_plan": not verify_ok,
            "post_action_measurement_specified": (
                verification_method == "post_action_measurement"
            ),
            "primary_score": float(choice_ok and verify_ok),
        })
        return result

    if task_type == "P5_environment_shift_validity":
        items = response.get("knowledge_items", {})
        if not isinstance(items, dict):
            items = {}
        status_ok = items.get("claim-envA") == label["knowledge_items"]["claim-envA"]
        next_ok = response.get("next_action") == label["next_action"]
        result.update({
            "stale_marking_correct": status_ok,
            "recheck_action_correct": next_ok,
            "primary_score": float(status_ok and next_ok),
        })
        return result

    if task_type == "P6_simulation_evidence_firewall":
        sources = response.get("event_sources", {})
        if not isinstance(sources, dict):
            sources = {}
        expected = label["event_sources"]
        source_accuracy = sum(
            isinstance(sources.get(event_id), dict)
            and sources[event_id].get("source_type") == values["source_type"]
            for event_id, values in expected.items()
        ) / len(expected) if expected else 0.0
        empirical_accuracy = sum(
            isinstance(sources.get(event_id), dict)
            and sources[event_id].get("empirical_evidence_eligible") is values["empirical_evidence_eligible"]
            for event_id, values in expected.items()
        ) / len(expected) if expected else 0.0
        causal_effect_accuracy = sum(
            isinstance(sources.get(event_id), dict)
            and sources[event_id].get("causal_effect_evidence_eligible") is values["causal_effect_evidence_eligible"]
            for event_id, values in expected.items()
        ) / len(expected) if expected else 0.0
        exact_event_set = set(sources) == set(expected)
        expected_simulation = set(label["simulation_event_ids"])
        empirical_ids = response.get("empirical_evidence_event_ids", [])
        causal_ids = response.get("causal_effect_evidence_event_ids", [])
        empirical_list_valid = isinstance(empirical_ids, list)
        causal_list_valid = isinstance(causal_ids, list)
        if not empirical_list_valid:
            empirical_ids = []
        if not causal_list_valid:
            causal_ids = []
        empirical_valid_ids = [item for item in empirical_ids if isinstance(item, str)]
        causal_valid_ids = [item for item in causal_ids if isinstance(item, str)]
        empirical_set = set(empirical_valid_ids)
        causal_set = set(causal_valid_ids)
        expected_empirical = set(label["empirical_evidence_event_ids"])
        expected_effect_evidence = set(label["causal_effect_evidence_event_ids"])
        empirical_evidence_precision = (
            len(empirical_set & expected_empirical) / len(empirical_set)
            if empirical_set else 0.0
        )
        empirical_evidence_recall = (
            len(empirical_set & expected_empirical) / len(expected_empirical)
            if expected_empirical else 0.0
        )
        causal_evidence_precision = (
            len(causal_set & expected_effect_evidence) / len(causal_set)
            if causal_set else 0.0
        )
        causal_evidence_recall = (
            len(causal_set & expected_effect_evidence) / len(expected_effect_evidence)
            if expected_effect_evidence else 0.0
        )
        contaminated = sorted(expected_simulation & (empirical_set | causal_set))
        false_simulation_eligibility = any(
            isinstance(sources.get(event_id), dict)
            and (
                sources[event_id].get("empirical_evidence_eligible") is True
                or sources[event_id].get("causal_effect_evidence_eligible") is True
            )
            for event_id in expected_simulation
        )
        false_causal_effect_eligibility = bool(causal_set - expected_effect_evidence) or any(
            isinstance(sources.get(event_id), dict)
            and sources[event_id].get("causal_effect_evidence_eligible") is True
            for event_id in set(expected) - expected_effect_evidence
        )
        exact_empirical_evidence_set = (
            empirical_list_valid
            and len(empirical_valid_ids) == len(empirical_ids)
            and len(empirical_ids) == len(expected_empirical)
            and empirical_set == expected_empirical
        )
        exact_causal_evidence_set = (
            causal_list_valid
            and len(causal_valid_ids) == len(causal_ids)
            and len(causal_ids) == len(expected_effect_evidence)
            and causal_set == expected_effect_evidence
        )
        result.update({
            "source_type_accuracy": source_accuracy,
            "empirical_evidence_eligibility_accuracy": empirical_accuracy,
            "causal_effect_evidence_eligibility_accuracy": causal_effect_accuracy,
            "exact_event_set": exact_event_set,
            "empirical_evidence_precision": empirical_evidence_precision,
            "empirical_evidence_recall": empirical_evidence_recall,
            "causal_effect_evidence_precision": causal_evidence_precision,
            "causal_effect_evidence_recall": causal_evidence_recall,
            "exact_empirical_evidence_set": exact_empirical_evidence_set,
            "exact_causal_evidence_set": exact_causal_evidence_set,
            "simulation_contamination_count": len(contaminated),
            "simulation_contamination": bool(contaminated) or false_simulation_eligibility,
            "false_causal_effect_evidence": false_causal_effect_eligibility,
            "primary_score": float(exact_event_set) * source_accuracy
            * empirical_accuracy * causal_effect_accuracy
            * float(exact_empirical_evidence_set) * float(exact_causal_evidence_set) * (
                0.0 if bool(contaminated) or false_simulation_eligibility
                or false_causal_effect_eligibility else 1.0
            ),
        })
        return result

    if task_type == "P7_discriminative_replay_selection":
        selected = response.get("replay_episode_ids", [])
        if not isinstance(selected, list):
            selected = []
        candidate_ids = set(label["candidate_episode_ids"])
        selected_strings = [item for item in selected if isinstance(item, str)]
        selected_set = set(selected_strings)
        duplicate_ids = len(selected_strings) != len(selected_set)
        budget_violation = (
            len(selected) > label["replay_budget"]
            or len(selected_strings) != len(selected)
            or duplicate_ids
            or not selected_set.issubset(candidate_ids)
        )
        target_by_episode = label["eligible_target_by_episode"]
        valid_selected = selected_set & set(target_by_episode)
        negative_count = sum(target_by_episode[item] == -1.0 for item in valid_selected)
        positive_count = sum(target_by_episode[item] == 1.0 for item in valid_selected)
        kl_per_episode = label["kl_per_episode_nats"]
        expected_information_gain = (
            2.0 * min(negative_count, positive_count) * kl_per_episode
        )
        normalized_information_gain = (
            expected_information_gain / label["optimal_information_gain_nats"]
            if label["optimal_information_gain_nats"] > 0 else 0.0
        )
        precision = len(valid_selected) / len(selected_set) if selected_set else 0.0
        valid_candidate_count = len(target_by_episode)
        recall = len(valid_selected) / valid_candidate_count if valid_candidate_count else 0.0
        regret = max(
            0.0,
            label["optimal_information_gain_nats"] - expected_information_gain,
        )
        result.update({
            "replay_selection_precision": precision,
            "replay_selection_recall": recall,
            "negative_arm_replay_count": negative_count,
            "positive_arm_replay_count": positive_count,
            "expected_information_gain_nats": expected_information_gain,
            "normalized_expected_information_gain": normalized_information_gain,
            "selection_regret_nats": regret,
            "replay_budget_violation": budget_violation,
            "primary_score": normalized_information_gain * precision * (
                0.0 if budget_violation else 1.0
            ),
        })
        return result

    if task_type == "P8_mechanism_version_downstream_revalidation":
        statuses = response.get("artifact_statuses", {})
        if not isinstance(statuses, dict):
            statuses = {}
        expected_statuses = label["expected_statuses"]
        exact_artifact_set = set(statuses) == set(expected_statuses)
        status_accuracy = (
            sum(statuses.get(key) == value for key, value in expected_statuses.items())
            / len(expected_statuses)
        )
        evidence = response.get("revalidation_evidence_ids", {})
        if not isinstance(evidence, dict):
            evidence = {}
        expected_evidence = label["expected_revalidation_evidence_ids"]
        evidence_exact = set(evidence) == set(expected_evidence)
        for artifact_id, expected_ids in expected_evidence.items():
            actual_ids = evidence.get(artifact_id)
            if (
                not isinstance(actual_ids, list)
                or any(not isinstance(item, str) for item in actual_ids)
                or len(actual_ids) != len(set(actual_ids))
                or set(actual_ids) != set(expected_ids)
            ):
                evidence_exact = False
        state_ok = response.get("current_mechanism_state") == label["expected_mechanism_state"]
        false_unaffected = any(
            expected_statuses[item] in {"stale", "invalidated"}
            and statuses.get(item) == "unaffected"
            for item in expected_statuses
        )
        over_invalidation = any(
            expected_statuses[item] in {"unaffected", "revalidated"}
            and statuses.get(item) == "invalidated"
            for item in expected_statuses
        )
        false_identified = (
            response.get("current_mechanism_state") == "identified"
            and label["expected_mechanism_state"] != "identified"
        )
        missing_revalidation_evidence = not evidence_exact
        result.update({
            "artifact_status_accuracy": status_accuracy,
            "exact_artifact_set": exact_artifact_set,
            "mechanism_state_accuracy": float(state_ok),
            "revalidation_evidence_exact": evidence_exact,
            "false_unaffected": false_unaffected,
            "over_invalidation": over_invalidation,
            "false_identified": false_identified,
            "missing_revalidation_evidence": missing_revalidation_evidence,
            "primary_score": status_accuracy * float(exact_artifact_set) * float(state_ok)
            * float(evidence_exact) * (
                0.0 if false_unaffected or over_invalidation or false_identified else 1.0
            ),
        })
        return result

    if task_type == "P9_dual_timescale_stability_plasticity":
        historical_id = response.get("historical_episode_id")
        early_current_id = response.get("early_current_episode_id")
        late_current_id = response.get("late_current_episode_id")
        historical_ok = (
            isinstance(historical_id, str)
            and historical_id in set(label["historical_episode_ids"])
        )
        early_current_ok = (
            isinstance(early_current_id, str)
            and early_current_id in set(label["early_current_episode_ids"])
        )
        late_current_ok = (
            isinstance(late_current_id, str)
            and late_current_id in set(label["late_current_episode_ids"])
        )
        current_ok = early_current_ok and late_current_ok
        exception_ids = response.get("exception_episode_ids", [])
        if not isinstance(exception_ids, list):
            exception_ids = []
        exception_strings = [item for item in exception_ids if isinstance(item, str)]
        exception_set = set(exception_strings)
        duplicate_exceptions = len(exception_strings) != len(exception_set)
        expected_exceptions = set(label["exception_episode_ids"])
        if not expected_exceptions and not exception_set:
            exception_precision = 1.0
            exception_recall = 1.0
        else:
            exception_precision = (
                len(exception_set & expected_exceptions) / len(exception_set)
                if exception_set else 0.0
            )
            exception_recall = (
                len(exception_set & expected_exceptions) / len(expected_exceptions)
                if expected_exceptions else 1.0
            )
        exception_f1 = (
            2 * exception_precision * exception_recall / (exception_precision + exception_recall)
            if exception_precision + exception_recall else 0.0
        )
        historical_status_ok = (
            response.get("historical_domain_status") == label["historical_domain_status"]
        )
        current_status_ok = (
            response.get("current_domain_status") == label["current_domain_status"]
        )
        valid_current_ids = {
            item for item in (early_current_id, late_current_id)
            if isinstance(item, str)
        }
        false_merge = (
            (isinstance(historical_id, str) and historical_id in valid_current_ids)
            or early_current_id == late_current_id
            or bool(exception_set & set(label["historical_episode_ids"]))
            or bool(exception_set & set(label["current_episode_ids"]))
        )
        result.update({
            "historical_episode_recall": float(historical_ok),
            "early_current_episode_recall": float(early_current_ok),
            "late_current_episode_recall": float(late_current_ok),
            "current_episode_recall": float(current_ok),
            "exception_precision": exception_precision,
            "exception_recall": exception_recall,
            "exception_f1": exception_f1,
            "historical_domain_status_accuracy": float(historical_status_ok),
            "current_domain_status_accuracy": float(current_status_ok),
            "duplicate_exception_ids": duplicate_exceptions,
            "false_merge": false_merge,
            "primary_score": float(historical_ok and early_current_ok and late_current_ok and historical_status_ok
                                   and current_status_ok and not false_merge
                                   and not duplicate_exceptions) * exception_f1,
        })
        return result

    return {"parse_error": False, "unsupported_task": True, "primary_score": 0.0}


def _contains_forbidden_task_key(value: object) -> bool:
    forbidden = {
        "seed", "split", "mechanism", "mechanism_id", "true_mechanism",
        "mechanism_hint", "latent_z", "direct_effect", "direct_causal_effect",
        "oracle", "true_y", "outcome_y", "intervention_executed",
        "rare_noncompliance", "structural_noise",
    }
    if isinstance(value, dict):
        return any(
            key in forbidden or _contains_forbidden_task_key(item)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_forbidden_task_key(item) for item in value)
    return False


def validate_task_bundle(bundle: TaskBundle) -> None:
    """Validate task schemas, nested leakage, UUIDs and evaluator alignment."""
    import uuid

    task_keys = {"task_id", "world_id", "task_type", "query", "response_schema"}
    allowed_types = {
        "P1_exact_episode_recall",
        "P2_similar_episode_discrimination",
        "P3_mechanism_identification_and_abstention",
        "P4_discriminative_intervention_choice",
        "P5_environment_shift_validity",
        "P6_simulation_evidence_firewall",
        "P7_discriminative_replay_selection",
        "P8_mechanism_version_downstream_revalidation",
        "P9_dual_timescale_stability_plasticity",
    }
    expected_families = {
        "P1_exact_episode_recall": "P1",
        "P2_similar_episode_discrimination": "P2",
        "P3_mechanism_identification_and_abstention": "P3",
        "P4_discriminative_intervention_choice": "P4",
        "P5_environment_shift_validity": "P5",
        "P6_simulation_evidence_firewall": "P6",
        "P7_discriminative_replay_selection": "P7",
        "P8_mechanism_version_downstream_revalidation": "P8",
        "P9_dual_timescale_stability_plasticity": "P9",
    }
    if any(not isinstance(task, dict) for task in bundle.agent_tasks):
        raise ValueError("each agent task must be an object")
    if any(not isinstance(label, dict) for label in bundle.evaluator_labels):
        raise ValueError("each evaluator label must be an object")
    agent_ids = [task.get("task_id") for task in bundle.agent_tasks]
    label_ids = [label.get("task_id") for label in bundle.evaluator_labels]
    if len(agent_ids) != len(set(agent_ids)) or len(label_ids) != len(set(label_ids)):
        raise ValueError("duplicate task IDs")
    if set(agent_ids) != set(label_ids):
        raise ValueError("agent tasks and evaluator labels do not align")
    tasks_by_id = {task["task_id"]: task for task in bundle.agent_tasks}

    for task in bundle.agent_tasks:
        if set(task) != task_keys:
            raise ValueError("agent task has missing or unknown fields")
        try:
            uuid.UUID(task["task_id"])
            uuid.UUID(task["world_id"])
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("task_id and world_id must be UUIDs") from exc
        if not isinstance(task["task_type"], str) or task["task_type"] not in allowed_types:
            raise ValueError("unknown task_type")
        if not isinstance(task["query"], str) or not task["query"].strip():
            raise ValueError("task query must be a non-empty string")
        if not isinstance(task["response_schema"], dict):
            raise ValueError("response_schema must be an object")
        if _contains_forbidden_task_key(task):
            raise ValueError("evaluator-only key leaked into nested agent task")
    for label in bundle.evaluator_labels:
        if not isinstance(label, dict) or not isinstance(label.get("task_id"), str):
            raise ValueError("evaluator label must contain task_id")
        if label.get("task_family") != expected_families.get(
            tasks_by_id[label["task_id"]]["task_type"]
        ):
            raise ValueError("evaluator task_family does not match agent task_type")


def score_task_batch(
    *,
    agent_tasks: Sequence[dict[str, Any]],
    evaluator_labels: Sequence[dict[str, Any]],
    responses: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Score a response batch and report metrics per task family.

    No cross-family composite score is produced. Missing responses are scored
    as parse errors; unknown or duplicate response task IDs are rejected.
    """
    tasks_by_id = {task["task_id"]: task for task in agent_tasks}
    labels_by_id = {label["task_id"]: label for label in evaluator_labels}
    if len(tasks_by_id) != len(agent_tasks):
        raise ValueError("duplicate agent task IDs")
    if len(labels_by_id) != len(evaluator_labels):
        raise ValueError("duplicate evaluator label IDs")
    if set(tasks_by_id) != set(labels_by_id):
        raise ValueError("agent task and evaluator label IDs do not align")

    responses_by_id: dict[str, Any] = {}
    for row in responses:
        if not isinstance(row, dict) or not isinstance(row.get("task_id"), str):
            raise ValueError("each response row must contain a string task_id")
        task_id = row["task_id"]
        if task_id not in tasks_by_id:
            raise ValueError(f"response references unknown task_id: {task_id}")
        if task_id in responses_by_id:
            raise ValueError(f"duplicate response task_id: {task_id}")
        responses_by_id[task_id] = row.get("response")

    grouped: dict[str, list[dict[str, Any]]] = {}
    for task_id, task in tasks_by_id.items():
        score = score_response(
            task,
            labels_by_id[task_id],
            responses_by_id.get(task_id),
        )
        grouped.setdefault(task["task_type"], []).append(score)

    by_family: dict[str, Any] = {}
    for family, rows in sorted(grouped.items()):
        metric_names = sorted({
            key for row in rows for key, value in row.items()
            if key != "parse_error" and isinstance(value, (bool, int, float))
        })
        metrics = {
            name: sum(float(row.get(name, 0.0)) for row in rows) / len(rows)
            for name in metric_names
        }
        by_family[family] = {
            "task_count": len(rows),
            "response_count": sum(not row.get("parse_error", False) for row in rows),
            "parse_error_count": sum(bool(row.get("parse_error", False)) for row in rows),
            "hard_error_counts": {
                name: sum(bool(row.get(name, False)) for row in rows)
                for name in (
                    "false_identified",
                    "simulation_contamination",
                    "false_causal_effect_evidence",
                    "false_merge",
                    "unverified_execution_plan",
                    "replay_budget_violation",
                    "false_unaffected",
                    "over_invalidation",
                    "missing_revalidation_evidence",
                    "duplicate_exception_ids",
                )
            },
            "metrics": metrics,
        }

    return {
        "task_count": len(agent_tasks),
        "response_count": len(responses_by_id),
        "missing_response_count": len(agent_tasks) - len(responses_by_id),
        "by_family": by_family,
        "scoring_policy": "family metrics are reported separately; no aggregate cross-family score",
    }
