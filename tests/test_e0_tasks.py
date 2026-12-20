import pytest
from awia.e0 import E0Config, E0Environment, InterveneAction, ProbeAction, TaskAction
from awia.e0_tasks import E0FamilySplits, make_observation_equivalent_pair, generate_rule_family, validate_family_splits


def test_observation_equivalent_rules_match_under_passive_actions():
    pair = make_observation_equivalent_pair(101)
    a = E0Environment(pair.rule_a, E0Config(initial_state=pair.initial_state), seed=1)
    b = E0Environment(pair.rule_b, E0Config(initial_state=pair.initial_state), seed=1)
    assert a.reset().observation == b.reset().observation
    for _ in range(3):
        va, vb = a.step(TaskAction(pair.passive_action)), b.step(TaskAction(pair.passive_action))
        assert va.observation == vb.observation
        assert va.feedback == vb.feedback
    pa = E0Environment(pair.rule_a, E0Config(initial_state=pair.initial_state), seed=2)
    pb = E0Environment(pair.rule_b, E0Config(initial_state=pair.initial_state), seed=2)
    assert pa.step(ProbeAction(0)).probe_result == pb.step(ProbeAction(0)).probe_result


def test_variable_intervention_separates_observation_equivalent_rules():
    pair = make_observation_equivalent_pair(102)
    a = E0Environment(pair.rule_a, E0Config(initial_state=pair.initial_state), seed=3)
    b = E0Environment(pair.rule_b, E0Config(initial_state=pair.initial_state), seed=3)
    ia = InterveneAction(action=pair.intervention_action, value=pair.intervention_value)
    assert a.step(ia).observation == b.step(ia).observation
    va, vb = a.step(TaskAction(pair.distinguishing_action)), b.step(TaskAction(pair.distinguishing_action))
    assert va.observation != vb.observation


def test_rule_families_are_deterministic_but_structurally_distinct():
    dense = generate_rule_family("dense_random", 11)
    cycle = generate_rule_family("permuted_cycle", 11)
    bridge = generate_rule_family("two_partition_bridge", 11)
    assert dense == generate_rule_family("dense_random", 11)
    assert cycle == generate_rule_family("permuted_cycle", 11)
    assert len({dense.transitions, cycle.transitions, bridge.transitions}) == 3


def test_family_splits_reject_overlap_and_missing_seed_assignments():
    splits = E0FamilySplits(("dense_random",), ("permuted_cycle",), ("two_partition_bridge",))
    seeds = {"dense_random": (1,), "permuted_cycle": (2,), "two_partition_bridge": (3,)}
    with pytest.warns(DeprecationWarning):
        validate_family_splits(splits, seeds)
    with pytest.warns(DeprecationWarning), pytest.raises(ValueError):
        validate_family_splits(E0FamilySplits(("dense_random",), ("dense_random",),
                                              ("two_partition_bridge",)), seeds)
    with pytest.warns(DeprecationWarning), pytest.raises(ValueError):
        validate_family_splits(splits, {"dense_random": (1,)})


def test_observation_equivalent_pair_requires_sufficient_dimensions():
    with pytest.raises(ValueError):
        make_observation_equivalent_pair(1, n_states=3)
