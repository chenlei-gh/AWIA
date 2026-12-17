from awia.models import MechanismRevisionModel, ParameterOnlyModel
from awia.synthetic import SwitchingCausalWorld, generate_stream


def test_world_respects_regime_semantics():
    world = SwitchingCausalWorld(seed=1, noise_std=0.0, intervention_probability=1.0)
    sample = world.sample("A_to_C")
    assert sample.b_intervened is True
    assert sample.c == 4.0 * sample.a


def test_stream_contains_requested_regimes():
    stream = generate_stream(seed=2, before_change=10, after_change=12)
    assert len(stream) == 22
    assert all(s.regime == "B_to_C" for s in stream[:10])
    assert all(s.regime == "A_to_C" for s in stream[10:])


def test_revision_model_can_select_new_parent_after_switch():
    stream = generate_stream(
        seed=3,
        before_change=300,
        after_change=300,
        noise_std=0.03,
        intervention_probability=0.7,
    )
    model = MechanismRevisionModel(window=100)
    for sample in stream:
        model.update(sample)
    assert model.selected_parent == "A"


def test_parameter_only_model_keeps_original_parent():
    stream = generate_stream(
        seed=4,
        before_change=100,
        after_change=100,
        noise_std=0.03,
        intervention_probability=0.7,
    )
    model = ParameterOnlyModel(window=50)
    for sample in stream:
        model.update(sample)
    assert model.fit is not None
    assert model.fit.parent == "B"
