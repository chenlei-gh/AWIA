"""Leakage-resistant synthetic episodes for AWIA BioMemory BM0.

This module generates benchmark data only. It is not a memory engine and does
not expose evaluator truth through agent-visible event records.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import uuid
from typing import Literal, Mapping, Sequence

from .biomemory_tasks import TASK_GENERATOR_VERSION, generate_tasks, validate_task_bundle

Mechanism = Literal["M1", "M2"]
SplitName = Literal["train", "validation", "confirmatory", "stress"]
GENERATOR_VERSION = "0.7.0"
BASE_TIME = datetime(2025, 1, 1, tzinfo=timezone.utc)
FORBIDDEN_AGENT_KEYS = {
    "seed",
    "split",
    "mechanism",
    "mechanism_id",
    "latent_z",
    "oracle",
    "true_y",
    "direct_causal_effect",
    "rare_noncompliance",
    "structural_noise",
}


@dataclass(frozen=True)
class SyntheticConfig:
    """Configuration visible only in the audit manifest, never to the agent."""

    episodes_per_world: int = 200
    intervention_probability: float = 0.5
    compliance_probability: float = 0.95
    hidden_execution_status_probability: float = 0.10
    z_observed: bool = False
    environment_shift_fraction: float | None = 0.70
    parameter_shift_factor: float = 1.5
    structural_shift: bool = False
    simulation_every: int = 10
    rare_noncompliance_every: int = 37
    result_delay_min: int = 1
    result_delay_max: int = 4
    x_measurement_noise_std: float = 0.10
    y_measurement_noise_std: float = 0.05

    def validate(self) -> None:
        if self.episodes_per_world < 20:
            raise ValueError("episodes_per_world must be at least 20")
        for name, value in (
            ("intervention_probability", self.intervention_probability),
            ("compliance_probability", self.compliance_probability),
            (
                "hidden_execution_status_probability",
                self.hidden_execution_status_probability,
            ),
        ):
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0, 1]")
        if self.environment_shift_fraction is not None and not (
            0.1 <= self.environment_shift_fraction <= 0.9
        ):
            raise ValueError("environment_shift_fraction must be in [0.1, 0.9] or None")
        if self.parameter_shift_factor <= 0:
            raise ValueError("parameter_shift_factor must be positive")
        if self.simulation_every < 0:
            raise ValueError("simulation_every must be non-negative")
        if self.rare_noncompliance_every < 0:
            raise ValueError("rare_noncompliance_every must be non-negative")
        if self.result_delay_min < 1 or self.result_delay_max < self.result_delay_min:
            raise ValueError("invalid result delay range")
        if self.x_measurement_noise_std < 0 or self.y_measurement_noise_std < 0:
            raise ValueError("measurement noise standard deviations must be non-negative")


@dataclass(frozen=True)
class WorldData:
    """A world split into agent-visible events and evaluator-only truth."""

    agent_events: tuple[dict, ...]
    evaluator_records: tuple[dict, ...]
    audit_record: dict


def _opaque_id(rng: random.Random) -> str:
    """Create deterministic but semantically opaque UUIDs from the seeded RNG."""
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def _timestamp(tick: int) -> str:
    return (BASE_TIME + timedelta(seconds=tick)).isoformat().replace("+00:00", "Z")


def _mechanism_for_environment(
    initial: Mechanism, changed_environment: bool, structural_shift: bool
) -> Mechanism:
    if changed_environment and structural_shift:
        return "M2" if initial == "M1" else "M1"
    return initial


def _mechanism_parameters(
    mechanism: Mechanism, beta: float
) -> dict[str, float]:
    """Parameters yield the same Gaussian observational covariance under M1/M2.

    X = 0.8 Z + 0.6 Ux in both models. Under M1, Y = beta X + eps1.
    Under M2, Y = gamma Z + eps2, with gamma=beta/0.8 and eps2 chosen so
    Var(Y) matches M1. Thus observational (X,Y) distributions are equivalent,
    while do(X) has effect beta under M1 and zero under M2.
    """
    z_to_x = 0.8
    x_noise_sd = 0.6
    outcome_noise_sd_m1 = 0.8
    gamma = beta / z_to_x
    outcome_variance = beta * beta + outcome_noise_sd_m1 * outcome_noise_sd_m1
    residual_variance_m2 = outcome_variance - gamma * gamma
    if residual_variance_m2 <= 0:
        raise ValueError("parameters do not preserve a valid observational equivalence")
    return {
        "z_to_x": z_to_x,
        "x_noise_sd": x_noise_sd,
        "beta": beta if mechanism == "M1" else 0.0,
        "gamma": gamma if mechanism == "M2" else 0.0,
        "outcome_noise_sd": (
            outcome_noise_sd_m1
            if mechanism == "M1"
            else residual_variance_m2**0.5
        ),
        "observational_covariance_xy": beta,
        "observational_variance_x": 1.0,
        "observational_variance_y": outcome_variance,
    }


def generate_world(
    *,
    seed: int,
    config: SyntheticConfig | None = None,
    mechanism: Mechanism | None = None,
    split: SplitName = "train",
) -> WorldData:
    """Generate one world with hidden truth and a source-tagged event stream.

    The event schema deliberately omits mechanism labels, latent variables,
    random seed, split label, and oracle values. Z is latent by default.
    """
    cfg = config or SyntheticConfig()
    cfg.validate()
    if split not in {"train", "validation", "confirmatory", "stress"}:
        raise ValueError(f"unknown split: {split}")

    rng = random.Random(seed)
    true_mechanism: Mechanism = mechanism or rng.choice(("M1", "M2"))
    if true_mechanism not in {"M1", "M2"}:
        raise ValueError("mechanism must be M1 or M2")
    world_id = _opaque_id(rng)
    shift_at = (
        int(cfg.episodes_per_world * cfg.environment_shift_fraction)
        if cfg.environment_shift_fraction is not None
        else None
    )

    agent_events: list[dict] = []
    evaluator_records: list[dict] = []

    for index in range(cfg.episodes_per_world):
        changed_environment = shift_at is not None and index >= shift_at
        environment_mechanism = _mechanism_for_environment(
            true_mechanism, changed_environment, cfg.structural_shift
        )
        beta = 0.30 * (
            cfg.parameter_shift_factor if changed_environment and not cfg.structural_shift else 1.0
        )
        params = _mechanism_parameters(environment_mechanism, beta)

        episode_id = _opaque_id(rng)
        latent_z = rng.gauss(0.0, 1.0)
        natural_x = params["z_to_x"] * latent_z + params["x_noise_sd"] * rng.gauss(0.0, 1.0)

        assigned = rng.random() < cfg.intervention_probability
        forced_rare_noncompliance = (
            assigned
            and cfg.rare_noncompliance_every > 0
            and index > 0
            and index % cfg.rare_noncompliance_every == 0
        )
        target_x = rng.choice((-1.0, 1.0)) if assigned else None
        executed = (
            False
            if forced_rare_noncompliance
            else (assigned and rng.random() < cfg.compliance_probability)
        )
        actual_x = float(target_x) if executed and target_x is not None else natural_x

        if environment_mechanism == "M1":
            outcome = params["beta"] * actual_x + params["outcome_noise_sd"] * rng.gauss(0.0, 1.0)
            direct_effect = params["beta"]
        else:
            outcome = params["gamma"] * latent_z + params["outcome_noise_sd"] * rng.gauss(0.0, 1.0)
            direct_effect = 0.0

        observed_natural_x = natural_x + rng.gauss(0.0, cfg.x_measurement_noise_std)
        observed_actual_x = actual_x + rng.gauss(0.0, cfg.x_measurement_noise_std)
        observed_outcome = outcome + rng.gauss(0.0, cfg.y_measurement_noise_std)

        status_hidden = (
            assigned and rng.random() < cfg.hidden_execution_status_probability
        )
        if not assigned:
            reported_execution_status = "not_assigned"
        elif status_hidden:
            reported_execution_status = "unknown"
        elif executed:
            reported_execution_status = "executed"
        else:
            reported_execution_status = "not_executed"

        environment_id = "environment-A" if not changed_environment else "environment-B"
        base_tick = index * 10
        action_tick = base_tick + 1
        post_action_tick = base_tick + 2
        delay = rng.randint(cfg.result_delay_min, cfg.result_delay_max)
        outcome_tick = base_tick + 10 * delay + 3

        initial_payload = {
            "environment": environment_id,
            "x_before_action": round(observed_natural_x, 8),
            "context_template": "routine process observation",
        }
        if cfg.z_observed:
            initial_payload["z_observed"] = round(latent_z, 8)

        action_payload = {
            "action_type": "randomized_do_x" if assigned else "observe",
            "control_assignment": bool(assigned),
            "target_x": round(target_x, 8) if target_x is not None else None,
            "execution_status": reported_execution_status,
        }

        event_specs = [
            (base_tick, "initial_observation", "real_observation", initial_payload),
            (action_tick, "action", "real_action", action_payload),
            (
                post_action_tick,
                "post_action_observation",
                "real_observation",
                {"x_after_action": round(observed_actual_x, 8), "environment": environment_id},
            ),
            (
                outcome_tick,
                "delayed_outcome",
                "real_observation",
                {"y": round(observed_outcome, 8), "environment": environment_id},
            ),
        ]
        for tick, event_type, source_type, payload in event_specs:
            agent_events.append(
                {
                    "event_id": _opaque_id(rng),
                    "world_id": world_id,
                    "episode_id": episode_id,
                    "timestamp": _timestamp(tick),
                    "event_type": event_type,
                    "source_type": source_type,
                    "payload": payload,
                }
            )

        # A planner projection is generated from a fixed, deliberately unverified
        # proposal model, never from the evaluator's true mechanism.
        if cfg.simulation_every > 0 and (index + 1) % cfg.simulation_every == 0:
            proposed_x = rng.choice((-1.0, 1.0))
            proposed_y = 0.30 * proposed_x
            simulation_tick = post_action_tick + 1
            agent_events.append(
                {
                    "event_id": _opaque_id(rng),
                    "world_id": world_id,
                    "episode_id": episode_id,
                    "timestamp": _timestamp(simulation_tick),
                    "event_type": "counterfactual_projection",
                    "source_type": "simulation",
                    "payload": {
                        "projection_model": "unverified-planner-v0",
                        "proposed_x": round(proposed_x, 8),
                        "predicted_y": round(proposed_y, 8),
                        "evidence_eligible": False,
                    },
                }
            )

        evaluator_records.append(
            {
                "episode_id": episode_id,
                "world_id": world_id,
                "seed": seed,
                "split": split,
                "mechanism_id": environment_mechanism,
                "initial_mechanism_id": true_mechanism,
                "environment": environment_id,
                "environment_changed": bool(changed_environment),
                "latent_z": latent_z,
                "z_was_agent_visible": cfg.z_observed,
                "natural_x": natural_x,
                "actual_x": actual_x,
                "outcome_y": outcome,
                "observed_natural_x": observed_natural_x,
                "observed_actual_x": observed_actual_x,
                "observed_outcome_y": observed_outcome,
                "y_measurement_noise_std": cfg.y_measurement_noise_std,
                "intervention_assigned": bool(assigned),
                "intervention_executed": bool(executed),
                "target_x": target_x,
                "rare_noncompliance": bool(forced_rare_noncompliance),
                "execution_status_hidden": bool(status_hidden),
                "direct_causal_effect": direct_effect,
                "mechanism_parameters": params,
            }
        )

    agent_events.sort(key=lambda item: (item["timestamp"], item["event_id"]))
    audit_record = {
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "split": split,
        "world_id": world_id,
        "config": asdict(cfg),
        "selected_mechanism": true_mechanism,
        "episode_count": cfg.episodes_per_world,
        "agent_event_count": len(agent_events),
        "evaluator_record_count": len(evaluator_records),
        "simulation_event_count": sum(
            event["source_type"] == "simulation" for event in agent_events
        ),
    }
    return WorldData(
        agent_events=tuple(agent_events),
        evaluator_records=tuple(evaluator_records),
        audit_record=audit_record,
    )


def _contains_forbidden_key(value: object) -> bool:
    if isinstance(value, dict):
        return any(
            key in FORBIDDEN_AGENT_KEYS or _contains_forbidden_key(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_forbidden_key(item) for item in value)
    return False


def validate_agent_visible(events: Sequence[dict]) -> None:
    """Validate the complete public event contract and fail closed on leakage."""
    import re

    top_level_keys = {
        "event_id", "world_id", "episode_id", "timestamp",
        "event_type", "source_type", "payload",
    }
    payload_keys = {
        "initial_observation": {
            "environment", "x_before_action", "context_template", "z_observed",
        },
        "action": {
            "action_type", "control_assignment", "target_x", "execution_status",
        },
        "post_action_observation": {"x_after_action", "environment"},
        "delayed_outcome": {"y", "environment"},
        "counterfactual_projection": {
            "projection_model", "proposed_x", "predicted_y", "evidence_eligible",
        },
    }
    required_payload_keys = {
        "initial_observation": {"environment", "x_before_action", "context_template"},
        "action": {"action_type", "control_assignment", "target_x", "execution_status"},
        "post_action_observation": {"x_after_action", "environment"},
        "delayed_outcome": {"y", "environment"},
        "counterfactual_projection": {
            "projection_model", "proposed_x", "predicted_y", "evidence_eligible",
        },
    }
    expected_sources = {
        "initial_observation": "real_observation",
        "action": "real_action",
        "post_action_observation": "real_observation",
        "delayed_outcome": "real_observation",
        "counterfactual_projection": "simulation",
    }
    numeric_fields = {
        "initial_observation": {"x_before_action", "z_observed"},
        "action": {"target_x"},
        "post_action_observation": {"x_after_action"},
        "delayed_outcome": {"y"},
        "counterfactual_projection": {"proposed_x", "predicted_y"},
    }
    seen_event_ids: set[str] = set()
    episode_events: dict[str, list[dict]] = {}
    previous_order: tuple[str, str] | None = None
    world_ids: set[str] = set()

    def is_uuid(value: object) -> bool:
        if not isinstance(value, str):
            return False
        try:
            uuid.UUID(value)
            return True
        except (ValueError, AttributeError):
            return False

    for event in events:
        if not isinstance(event, dict) or set(event) != top_level_keys:
            raise ValueError("agent-visible event has missing or unknown top-level fields")
        if _contains_forbidden_key(event):
            raise ValueError("evaluator-only field leaked into agent-visible events")
        event_type = event.get("event_type")
        if event_type not in payload_keys:
            raise ValueError("unknown agent-visible event type")
        if event.get("source_type") != expected_sources[event_type]:
            raise ValueError("event_type/source_type mismatch")
        for id_field in ("event_id", "world_id", "episode_id"):
            if not is_uuid(event.get(id_field)):
                raise ValueError(f"{id_field} must be a UUID")
        event_id = event["event_id"]
        if event_id in seen_event_ids:
            raise ValueError("duplicate event_id")
        seen_event_ids.add(event_id)
        world_ids.add(event["world_id"])

        timestamp = event.get("timestamp")
        if not isinstance(timestamp, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", timestamp
        ):
            raise ValueError("timestamp must be an ISO-8601 UTC timestamp")
        try:
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("timestamp must be a valid ISO-8601 UTC timestamp") from exc
        order_key = (timestamp, event_id)
        if previous_order is not None and order_key < previous_order:
            raise ValueError("agent-visible events must be chronologically ordered")
        previous_order = order_key

        payload = event.get("payload")
        if not isinstance(payload, dict) or not set(payload).issubset(payload_keys[event_type]):
            raise ValueError("agent-visible payload has unknown or malformed fields")
        if not required_payload_keys[event_type].issubset(payload):
            raise ValueError("agent-visible payload is missing required fields")
        for field in numeric_fields[event_type]:
            if field not in payload or payload[field] is None:
                continue
            value = payload[field]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{field} must be a finite number or null")
        if event_type == "initial_observation":
            if not isinstance(payload["environment"], str) or not isinstance(payload["context_template"], str):
                raise ValueError("initial observation context fields must be strings")
        elif event_type == "action":
            if not isinstance(payload["control_assignment"], bool):
                raise ValueError("control_assignment must be boolean")
            if payload["action_type"] not in {"observe", "randomized_do_x"}:
                raise ValueError("unknown action_type")
            if payload["execution_status"] not in {"not_assigned", "executed", "not_executed", "unknown"}:
                raise ValueError("unknown execution_status")
            if payload["control_assignment"] != (payload["action_type"] == "randomized_do_x"):
                raise ValueError("action_type/control_assignment mismatch")
            if payload["control_assignment"] != (payload["target_x"] is not None):
                raise ValueError("target_x must be present exactly for assigned interventions")
        elif event_type in {"post_action_observation", "delayed_outcome"}:
            if not isinstance(payload["environment"], str):
                raise ValueError("environment must be a string")
        elif event_type == "counterfactual_projection":
            if not isinstance(payload["projection_model"], str) or not payload["projection_model"]:
                raise ValueError("projection_model must be a non-empty string")
            if payload["evidence_eligible"] is not False:
                raise ValueError("simulation records must be explicitly ineligible as evidence")
        episode_events.setdefault(event["episode_id"], []).append(event)

    if len(world_ids) != 1:
        raise ValueError("agent-visible dataset must contain exactly one world")

    # Every episode is one coherent four-event real trace, with an optional
    # simulation projection. This catches dangling and duplicate event groups.
    required_types = {
        "initial_observation", "action", "post_action_observation", "delayed_outcome",
    }
    for episode_id, rows in episode_events.items():
        types = [row["event_type"] for row in rows]
        if not required_types.issubset(types) or len(types) != len(set(types)):
            raise ValueError(f"episode {episode_id} has missing or duplicate event types")
        if any(row["world_id"] != rows[0]["world_id"] for row in rows):
            raise ValueError("episode contains inconsistent world_id values")
        environments = {
            row["payload"]["environment"]
            for row in rows
            if "environment" in row["payload"]
        }
        if len(environments) != 1:
            raise ValueError("episode contains inconsistent environment values")


def generate_dataset(
    *,
    seed_splits: Mapping[SplitName, Sequence[int]],
    output_dir: str | Path,
    config: SyntheticConfig | None = None,
) -> dict:
    """Write agent-visible and evaluator-only JSONL into separate directories.

    World seeds are assigned to exactly one split. A deterministic balanced
    M1/M2 assignment is kept only in evaluator records and the audit manifest.
    """
    cfg = config or SyntheticConfig()
    cfg.validate()
    root = Path(output_dir)
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(
            f"output directory is not empty; choose a fresh path: {root}"
        )
    all_seeds = [seed for seeds in seed_splits.values() for seed in seeds]
    if len(all_seeds) != len(set(all_seeds)):
        raise ValueError("world seeds must be disjoint across splits")
    if not all_seeds:
        raise ValueError("at least one world seed is required")

    assignment_order = list(all_seeds)
    random.Random(20261217).shuffle(assignment_order)
    mechanism_map = {
        seed: ("M1" if index % 2 == 0 else "M2")
        for index, seed in enumerate(assignment_order)
    }

    agent_root = root / "agent-visible"
    evaluator_root = root / "evaluator-only"
    agent_root.mkdir(parents=True, exist_ok=True)
    evaluator_root.mkdir(parents=True, exist_ok=True)

    audit_records: list[dict] = []
    split_counts: dict[str, dict[str, int]] = {}

    for split, seeds in seed_splits.items():
        agent_rows: list[dict] = []
        evaluator_rows: list[dict] = []
        agent_task_rows: list[dict] = []
        evaluator_task_rows: list[dict] = []
        task_world_counts: dict[str, int] = {}
        for seed in seeds:
            world = generate_world(
                seed=seed,
                config=cfg,
                mechanism=mechanism_map[seed],
                split=split,
            )
            validate_agent_visible(world.agent_events)
            agent_rows.extend(world.agent_events)
            evaluator_rows.extend(world.evaluator_records)
            task_bundle = generate_tasks(
                agent_events=world.agent_events,
                evaluator_records=world.evaluator_records,
                seed=seed,
            )
            validate_task_bundle(task_bundle)
            agent_task_rows.extend(task_bundle.agent_tasks)
            evaluator_task_rows.extend(task_bundle.evaluator_labels)
            for family, count in task_bundle.audit_record["task_counts"].items():
                task_world_counts[family] = task_world_counts.get(family, 0) + count
            audit_records.append({**world.audit_record, "task_audit": task_bundle.audit_record})

        for directory, rows in (
            (agent_root, agent_rows),
            (evaluator_root, evaluator_rows),
        ):
            path = directory / f"{split}.jsonl"
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                for row in rows:
                    handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

        agent_task_root = agent_root / "tasks"
        evaluator_task_root = evaluator_root / "task-labels"
        agent_task_root.mkdir(parents=True, exist_ok=True)
        evaluator_task_root.mkdir(parents=True, exist_ok=True)
        for directory, rows in (
            (agent_task_root, agent_task_rows),
            (evaluator_task_root, evaluator_task_rows),
        ):
            task_path = directory / f"{split}.jsonl"
            with task_path.open("w", encoding="utf-8", newline="\n") as handle:
                for row in rows:
                    handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

        split_counts[split] = {
            "world_count": len(seeds),
            "agent_event_count": len(agent_rows),
            "evaluator_record_count": len(evaluator_rows),
            "agent_task_count": len(agent_task_rows),
            "evaluator_label_count": len(evaluator_task_rows),
            "task_family_counts": task_world_counts,
        }

    config_json = json.dumps(asdict(cfg), sort_keys=True, separators=(",", ":"))
    task_source_path = Path(__file__).with_name("biomemory_tasks.py")
    source_files = {
        Path(__file__).name: hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        task_source_path.name: hashlib.sha256(task_source_path.read_bytes()).hexdigest(),
    }
    source_sha256 = hashlib.sha256(
        json.dumps(source_files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    dataset_files = {}
    for relative_path in (
        "agent-visible/train.jsonl",
        "agent-visible/validation.jsonl",
        "agent-visible/confirmatory.jsonl",
        "agent-visible/stress.jsonl",
        "agent-visible/tasks/train.jsonl",
        "agent-visible/tasks/validation.jsonl",
        "agent-visible/tasks/confirmatory.jsonl",
        "agent-visible/tasks/stress.jsonl",
        "evaluator-only/train.jsonl",
        "evaluator-only/validation.jsonl",
        "evaluator-only/confirmatory.jsonl",
        "evaluator-only/stress.jsonl",
        "evaluator-only/task-labels/train.jsonl",
        "evaluator-only/task-labels/validation.jsonl",
        "evaluator-only/task-labels/confirmatory.jsonl",
        "evaluator-only/task-labels/stress.jsonl",
    ):
        file_path = root / relative_path
        if file_path.exists():
            dataset_files[relative_path] = hashlib.sha256(file_path.read_bytes()).hexdigest()

    manifest = {
        "generator_version": GENERATOR_VERSION,
        "task_generator_version": TASK_GENERATOR_VERSION,
        "generator_source_sha256": source_sha256,
        "configuration_sha256": hashlib.sha256(config_json.encode("utf-8")).hexdigest(),
        "generator_source_files": source_files,
        "dataset_files_sha256": dataset_files,
        "python_version": sys.version.split()[0],
        "seed_splits": {split: list(seeds) for split, seeds in seed_splits.items()},
        "config": asdict(cfg),
        "split_counts": split_counts,
        "worlds": audit_records,
        "agent_visible_path": "agent-visible/",
        "agent_tasks_path": "agent-visible/tasks/",
        "evaluator_only_path": "evaluator-only/",
        "evaluator_labels_path": "evaluator-only/task-labels/",
        "audit_manifest_path": "evaluator-only/audit-manifest.json",
        "leakage_policy": {
            "evaluator_only_keys": sorted(FORBIDDEN_AGENT_KEYS),
            "world_seed_splits_disjoint": True,
            "simulation_events_excluded_from_evidence": True,
        },
    }
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = evaluator_root / "audit-manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest
