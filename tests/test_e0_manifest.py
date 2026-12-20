import json
import pytest
from awia.e0_manifest import E0DatasetPlan, E0RuleSpec, build_dataset_manifest


def plan():
    return E0DatasetPlan(
        train=(E0RuleSpec("tr-1", "dense_random", 1),
               E0RuleSpec("tr-2", "permuted_cycle", 2)),
        validation=(E0RuleSpec("va-1", "dense_random", 11),),
        hidden_test_iid=(E0RuleSpec("iid-1", "permuted_cycle", 12),),
        hidden_test_ood=(E0RuleSpec("ood-1", "two_partition_bridge", 21),),
    )


def test_manifest_is_deterministic_and_hashes_all_entries():
    a, b = build_dataset_manifest(plan()), build_dataset_manifest(plan())
    assert a == b
    assert a.manifest_sha256 == b.manifest_sha256
    assert len(a.entries) == 5
    assert a.schema_version == "awia-e0-manifest-v2"
    assert all(entry.n_probe_channels == 2 for entry in a.entries)
    decoded = json.loads(a.to_json())
    assert decoded["manifest_sha256"] == a.manifest_sha256
    assert len({x["rule_sha256"] for x in decoded["entries"]}) == 5


def test_manifest_separates_iid_and_ood_hidden_tests():
    manifest = build_dataset_manifest(plan())
    by_split = {split: {e.family_id for e in manifest.entries if e.split == split}
                for split in ("train", "validation", "hidden_test_iid", "hidden_test_ood")}
    assert by_split["hidden_test_iid"] <= by_split["train"]
    assert not (by_split["hidden_test_ood"] & by_split["train"])


def test_duplicate_instance_ids_are_rejected():
    p = plan()
    bad = E0DatasetPlan((p.train[0], E0RuleSpec("tr-1", "permuted_cycle", 3)),
                        p.validation, p.hidden_test_iid, p.hidden_test_ood)
    with pytest.raises(ValueError):
        bad.validate()


def test_duplicate_rule_identity_across_splits_is_rejected():
    p = plan()
    bad = E0DatasetPlan(p.train, (E0RuleSpec("va-dup", "dense_random", 1),),
                        p.hidden_test_iid, p.hidden_test_ood)
    with pytest.raises(ValueError):
        bad.validate()


def test_ood_family_overlap_is_rejected():
    p = plan()
    bad = E0DatasetPlan(p.train, p.validation, p.hidden_test_iid,
                        (E0RuleSpec("ood-dup-family", "dense_random", 99),))
    with pytest.raises(ValueError):
        bad.validate()


def test_validation_and_iid_must_use_seen_families():
    p = plan()
    bad = E0DatasetPlan(p.train, p.validation,
                        (E0RuleSpec("iid-new-family", "two_partition_bridge", 90),),
                        p.hidden_test_ood)
    with pytest.raises(ValueError):
        bad.validate()


def test_empty_splits_are_rejected():
    p = plan()
    bad = E0DatasetPlan((), p.validation, p.hidden_test_iid, p.hidden_test_ood)
    with pytest.raises(ValueError):
        bad.validate()


def test_manifest_entry_order_is_split_order_then_plan_order():
    manifest = build_dataset_manifest(plan())
    assert [entry.split for entry in manifest.entries] == [
        "train", "train", "validation", "hidden_test_iid", "hidden_test_ood"
    ]


def test_probe_channel_count_is_part_of_rule_and_manifest_identity():
    baseline = plan()
    changed = E0DatasetPlan(
        train=(E0RuleSpec("tr-1", "dense_random", 1, n_probe_channels=1),
               baseline.train[1]),
        validation=baseline.validation,
        hidden_test_iid=baseline.hidden_test_iid,
        hidden_test_ood=baseline.hidden_test_ood,
    )
    a = build_dataset_manifest(baseline)
    b = build_dataset_manifest(changed)
    assert a.entries[0].n_probe_channels == 2
    assert b.entries[0].n_probe_channels == 1
    assert a.entries[0].rule_sha256 != b.entries[0].rule_sha256
    assert a.manifest_sha256 != b.manifest_sha256


def test_manifest_rule_spec_rejects_bool_and_invalid_dimensions():
    for spec in (
        E0RuleSpec("bad-seed", "dense_random", True),
        E0RuleSpec("bad-probes", "dense_random", 1, n_probe_channels=True),
        E0RuleSpec("bad-family", "unknown", 1),
    ):
        with pytest.raises(ValueError):
            spec.validate()


def test_dataset_plan_rejects_mutable_split_containers():
    p = plan()
    bad = E0DatasetPlan(list(p.train), p.validation, p.hidden_test_iid, p.hidden_test_ood)
    with pytest.raises(ValueError):
        bad.validate()
