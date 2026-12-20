"""Frozen, reproducible E0 dataset manifests for harness-side evaluation."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json

from .e0_tasks import generate_rule_family


_SPLITS = ("train", "validation", "hidden_test_iid", "hidden_test_ood")


@dataclass(frozen=True)
class E0RuleSpec:
    instance_id: str
    family_id: str
    seed: int
    n_states: int = 8
    n_actions: int = 3
    n_observation_symbols: int = 4
    n_probe_channels: int = 2

    def validate(self) -> None:
        if (not isinstance(self.instance_id, str) or not self.instance_id.strip()
                or not isinstance(self.family_id, str) or not self.family_id.strip()):
            raise ValueError("instance_id and family_id must be non-empty strings")
        if self.family_id not in {"dense_random", "permuted_cycle", "two_partition_bridge"}:
            raise ValueError("unsupported rule family")
        for name in ("seed", "n_states", "n_actions", "n_observation_symbols", "n_probe_channels"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
        if self.n_states < 4 or self.n_actions < 2:
            raise ValueError("manifest rule specs require >=4 states and >=2 actions")
        if not 2 <= self.n_observation_symbols <= self.n_states:
            raise ValueError("invalid observation symbol count")
        if self.n_probe_channels < 0:
            raise ValueError("n_probe_channels must be non-negative")

    @property
    def identity(self) -> tuple[str, int, int, int, int, int]:
        return (self.family_id, self.seed, self.n_states, self.n_actions,
                self.n_observation_symbols, self.n_probe_channels)


@dataclass(frozen=True)
class E0DatasetPlan:
    train: tuple[E0RuleSpec, ...]
    validation: tuple[E0RuleSpec, ...]
    hidden_test_iid: tuple[E0RuleSpec, ...]
    hidden_test_ood: tuple[E0RuleSpec, ...]

    def validate(self) -> None:
        groups = {name: getattr(self, name) for name in _SPLITS}
        for name, specs in groups.items():
            if not isinstance(specs, tuple):
                raise ValueError(f"{name} split must be an immutable tuple")
            if not specs:
                raise ValueError(f"{name} split must not be empty")
            for spec in specs:
                if not isinstance(spec, E0RuleSpec):
                    raise ValueError(f"{name} split entries must be E0RuleSpec instances")
                spec.validate()
        all_specs = [spec for specs in groups.values() for spec in specs]
        ids = [spec.instance_id for spec in all_specs]
        if len(ids) != len(set(ids)):
            raise ValueError("instance_id values must be globally unique")
        identities = [spec.identity for spec in all_specs]
        if len(identities) != len(set(identities)):
            raise ValueError("same family/seed/config identity appears in multiple splits")

        train_families = {spec.family_id for spec in self.train}
        validation_families = {spec.family_id for spec in self.validation}
        iid_families = {spec.family_id for spec in self.hidden_test_iid}
        ood_families = {spec.family_id for spec in self.hidden_test_ood}
        if not validation_families <= train_families:
            raise ValueError("validation must use training rule families")
        if not iid_families <= train_families:
            raise ValueError("hidden_test_iid must use training rule families")
        if ood_families & (train_families | validation_families | iid_families):
            raise ValueError("hidden_test_ood families must be absent from all other splits")


@dataclass(frozen=True)
class E0ManifestEntry:
    instance_id: str
    split: str
    family_id: str
    seed: int
    n_states: int
    n_actions: int
    n_observation_symbols: int
    n_probe_channels: int
    rule_sha256: str


@dataclass(frozen=True)
class E0DatasetManifest:
    schema_version: str
    entries: tuple[E0ManifestEntry, ...]
    manifest_sha256: str

    def payload(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "entries": [asdict(entry) for entry in self.entries],
        }

    def to_json(self) -> str:
        document = self.payload()
        document["manifest_sha256"] = self.manifest_sha256
        return json.dumps(document, sort_keys=True, separators=(",", ":"))


def _canonical_rule_digest(rule) -> str:
    payload = {
        "transitions": rule.transitions,
        "observation_map": rule.observation_map,
        "reward_states": sorted(rule.reward_states),
        "probe_maps": rule.probe_maps,
        "intervention_transitions": rule.intervention_transitions,
        "n_observation_symbols": rule.n_observation_symbols,
        "probe_output_cardinalities": rule.probe_output_cardinalities,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_dataset_manifest(plan: E0DatasetPlan) -> E0DatasetManifest:
    """Generate deterministic rule instances and a frozen, harness-only manifest."""
    plan.validate()
    entries: list[E0ManifestEntry] = []
    for split in _SPLITS:
        for spec in getattr(plan, split):
            rule = generate_rule_family(
                spec.family_id,
                spec.seed,
                n_states=spec.n_states,
                n_actions=spec.n_actions,
                n_observation_symbols=spec.n_observation_symbols,
                n_probe_channels=spec.n_probe_channels,
            )
            entries.append(E0ManifestEntry(
                instance_id=spec.instance_id,
                split=split,
                family_id=spec.family_id,
                seed=spec.seed,
                n_states=spec.n_states,
                n_actions=spec.n_actions,
                n_observation_symbols=spec.n_observation_symbols,
                n_probe_channels=spec.n_probe_channels,
                rule_sha256=_canonical_rule_digest(rule),
            ))
    rule_hashes = [entry.rule_sha256 for entry in entries]
    if len(rule_hashes) != len(set(rule_hashes)):
        raise ValueError("duplicate generated rule fingerprints across dataset splits")
    payload = {
        "schema_version": "awia-e0-manifest-v2",
        "entries": [asdict(entry) for entry in entries],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()
    return E0DatasetManifest("awia-e0-manifest-v2", tuple(entries), digest)
