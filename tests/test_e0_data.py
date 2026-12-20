import pytest
from awia.e0_data import E0SeedSplits, generate_split_rules


def test_seed_splits_are_deterministic_and_disjoint():
    splits = E0SeedSplits(train=(1, 2, 3), validation=(10,), hidden_test=(20, 21))
    with pytest.warns(DeprecationWarning):
        left = generate_split_rules(splits)
    with pytest.warns(DeprecationWarning):
        right = generate_split_rules(splits)
    assert left == right
    assert len(left["train"]) == 3 and len(left["validation"]) == 1
    assert len(left["hidden_test"]) == 2


def test_seed_split_overlap_is_rejected():
    with pytest.warns(DeprecationWarning), pytest.raises(ValueError):
        E0SeedSplits(train=(1, 2), validation=(2,), hidden_test=(3,)).validate()


def test_empty_or_duplicate_split_is_rejected():
    with pytest.warns(DeprecationWarning), pytest.raises(ValueError):
        E0SeedSplits(train=(1,), validation=(), hidden_test=(3,)).validate()
    with pytest.warns(DeprecationWarning), pytest.raises(ValueError):
        E0SeedSplits(train=(1, 1), validation=(2,), hidden_test=(3,)).validate()
