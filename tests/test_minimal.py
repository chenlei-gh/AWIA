from awia.models import MechanismRevisionModel, ParameterOnlyModel, fit_single_parent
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



def test_no_intervention_can_leave_parent_identity_unidentified():
    stream = generate_stream(
        seed=11,
        before_change=100,
        after_change=100,
        noise_std=0.05,
        intervention_probability=0.0,
        b_noise_std=0.0,
    )
    post_change = stream[100:]
    fit_a = fit_single_parent(post_change, "A")
    fit_b = fit_single_parent(post_change, "B")
    # Since B=2A exactly in this setting, either parent gives the same
    # observational predictions. Tiny floating-point differences are allowed.
    assert abs(fit_a.bic - fit_b.bic) < 1e-6



def test_parameter_drift_control_keeps_same_parent():
    stream = generate_stream(
        seed=21,
        before_change=300,
        after_change=300,
        noise_std=0.03,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime="B_to_C_scaled",
    )
    model = MechanismRevisionModel(window=100)
    for sample in stream:
        model.update(sample)
    assert model.selected_parent == "B"
    assert model.fit is not None
    assert abs(model.fit.slope - 2.0) < 0.15


def test_measurement_noise_shift_preserves_latent_mechanism():
    clean = generate_stream(
        seed=31,
        before_change=20,
        after_change=20,
        noise_std=0.0,
        intervention_probability=0.5,
        post_change_regime="B_to_C",
        measurement_noise_before=0.0,
        measurement_noise_after=0.0,
    )
    noisy = generate_stream(
        seed=31,
        before_change=20,
        after_change=20,
        noise_std=0.0,
        intervention_probability=0.5,
        post_change_regime="B_to_C",
        measurement_noise_before=0.0,
        measurement_noise_after=1.0,
    )
    assert all(a.c_true == b.c_true for a, b in zip(clean, noisy))
    assert all(a.c == b.c for a, b in zip(clean[:20], noisy[:20]))
    assert any(a.c != b.c for a, b in zip(clean[20:], noisy[20:]))


def test_hidden_confounder_is_not_in_observed_record():
    from awia.synthetic import generate_hidden_confounding_records

    observational = generate_hidden_confounding_records(
        seed=42, num_samples=3000, intervene_a=False
    )
    randomized_a = generate_hidden_confounding_records(
        seed=43, num_samples=3000, intervene_a=True
    )
    assert not hasattr(observational[0].observation, "latent_u")
    assert not hasattr(observational[0].observation, "c_true")
    fit_obs_a = fit_single_parent(
        [record.observation for record in observational], "A"
    )
    fit_do_a = fit_single_parent(
        [record.observation for record in randomized_a], "A"
    )
    assert fit_obs_a.slope > 1.5
    assert abs(fit_do_a.slope) < 0.1


def test_hidden_confounding_makes_known_candidate_model_choose_false_direct_parent():
    from awia.synthetic import generate_hidden_confounding_records

    observational = generate_hidden_confounding_records(
        seed=99, num_samples=1000, intervene_a=False
    )
    model = MechanismRevisionModel(window=200)
    for record in observational:
        model.update(record.observation)
    # There is no A -> C edge in the generator; A is only a proxy for U.
    assert model.selected_parent == "A"


def test_nonlinear_mechanism_changes_function_but_not_parent():
    stream = generate_stream(
        seed=55,
        before_change=20,
        after_change=20,
        noise_std=0.0,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime="B_to_C_nonlinear",
    )
    assert all(sample.regime == "B_to_C" for sample in stream[:20])
    assert all(sample.regime == "B_to_C_nonlinear" for sample in stream[20:])
    for sample in stream[20:]:
        assert abs(sample.c_true - (sample.b + 2.0 * (sample.b ** 2 - 2.5))) < 1e-10


def test_intervention_assignment_is_separate_from_actual_compliance():
    stream = generate_stream(
        seed=71,
        before_change=1000,
        after_change=1,
        noise_std=0.0,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime="B_to_C",
        intervention_compliance=0.6,
        intervention_target_mean=2.0,
    )
    assigned = [sample for sample in stream if sample.b_assigned]
    controls = [sample for sample in stream if not sample.b_assigned]
    assert assigned and controls
    compliance = sum(sample.b_intervened for sample in assigned) / len(assigned)
    assert 0.5 < compliance < 0.7
    assert all(not sample.b_intervened for sample in controls)
    assert all(sample.b_assigned for sample in stream if sample.b_intervened)


def test_environment_distribution_shift_does_not_change_world_parent():
    stream = generate_stream(
        seed=72,
        before_change=200,
        after_change=200,
        noise_std=0.0,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime="B_to_C",
        a_mean_before=0.0,
        a_mean_after=3.0,
    )
    assert all(sample.regime == "B_to_C" for sample in stream)
    assert abs(sum(s.a for s in stream[200:]) / 200 - 3.0) < 0.3
    assert all(abs(sample.c_true - 3.0 * sample.b) < 1e-10 for sample in stream)


def test_causal_status_does_not_promote_predictive_selection_to_cause():
    from awia.causal_status import CausalClaimEvidence, assess_causal_claim

    result = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="adequate",
            candidate_space_exhaustive=None,
            function_space_validated=True,
            unique_claim_identified=False,
            partial_constraints_identified=True,
        )
    )
    assert result.status == "partially_identified"


def test_causal_status_marks_unresolved_observational_equivalence():
    from awia.causal_status import CausalClaimEvidence, assess_causal_claim

    result = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="adequate",
            candidate_space_exhaustive=True,
            function_space_validated=True,
            unique_claim_identified=False,
            partial_constraints_identified=False,
        )
    )
    assert result.status == "unidentified"


def test_causal_status_rejects_function_family_misspecification():
    from awia.causal_status import CausalClaimEvidence, assess_causal_claim

    result = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="adequate",
            candidate_space_exhaustive=True,
            function_space_validated=False,
            unique_claim_identified=False,
        )
    )
    assert result.status == "model_misspecified"


def test_causal_status_requires_verified_intervention_compliance():
    from awia.causal_status import CausalClaimEvidence, assess_causal_claim

    assigned_only = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="adequate",
            candidate_space_exhaustive=True,
            function_space_validated=True,
            unique_claim_identified=True,
            randomized_intervention_verified=True,
            intervention_compliance_verified=False,
        )
    )
    received_verified = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="adequate",
            candidate_space_exhaustive=True,
            function_space_validated=True,
            unique_claim_identified=True,
            randomized_intervention_verified=True,
            intervention_compliance_verified=True,
        )
    )
    assert assigned_only.status == "unidentified"
    assert received_verified.status == "identified"


def test_mechanism_cell_separates_predictive_winner_from_causal_status():
    from awia.causal_status import CausalAssessment
    from awia.mechanism_cell import (
        CandidateScore,
        EvidenceRef,
        MechanismCandidate,
        MechanismCell,
    )

    evidence = EvidenceRef(
        evidence_id="obs-001",
        kind="observation",
        source="synthetic://observational-split",
        environment_id="env-1",
    )
    candidate_a = MechanismCandidate(
        candidate_id="candidate-a",
        target="C",
        parents=("A",),
        function_family="linear",
        evidence_ids=("obs-001",),
    )
    candidate_b = MechanismCandidate(
        candidate_id="candidate-b",
        target="C",
        parents=("B",),
        function_family="linear",
        evidence_ids=("obs-001",),
    )
    cell = MechanismCell(
        cell_id="cell-C",
        target="C",
        candidates=(candidate_a, candidate_b),
        scores=(
            CandidateScore("candidate-a", "bic", 10.0, "obs-001", "validation"),
            CandidateScore("candidate-b", "bic", 12.0, "obs-001", "validation"),
        ),
        evidence=(evidence,),
        selected_candidate_id="candidate-a",
        assessment=CausalAssessment(
            "unidentified",
            "Observational fit does not identify a direct causal parent.",
        ),
    )
    assert cell.predictive_winner == "candidate-a"
    assert cell.selected_candidate_id == "candidate-a"
    assert cell.assessment.status == "unidentified"


def test_mechanism_cell_keeps_parent_set_and_function_family_orthogonal():
    from awia.mechanism_cell import MechanismCandidate

    linear = MechanismCandidate(
        candidate_id="linear-B",
        target="C",
        parents=("B",),
        function_family="linear",
    )
    quadratic = MechanismCandidate(
        candidate_id="quadratic-B",
        target="C",
        parents=("B",),
        function_family="quadratic",
    )
    assert linear.parents == quadratic.parents == ("B",)
    assert linear.function_family != quadratic.function_family


def test_mechanism_cell_distinguishes_assignment_from_received_evidence():
    from awia.mechanism_cell import EvidenceRef, MechanismCell

    assignment = EvidenceRef(
        evidence_id="assign-1",
        kind="intervention_assignment",
        source="experiment://randomization-log",
    )
    received = EvidenceRef(
        evidence_id="received-1",
        kind="intervention_received",
        source="experiment://actuation-measurement",
    )
    cell = MechanismCell(
        cell_id="cell-C",
        target="C",
        evidence=(assignment, received),
    )
    assert cell.evidence[0].kind != cell.evidence[1].kind


def test_mechanism_cell_rejects_unknown_evidence_and_candidate_references():
    import pytest
    from awia.mechanism_cell import EvidenceRef, MechanismCandidate, MechanismCell

    with pytest.raises(ValueError):
        EvidenceRef("bad-kind", "guess", "unit://source")
    candidate = MechanismCandidate(
        candidate_id="candidate",
        target="C",
        parents=("B",),
        function_family="linear",
        evidence_ids=("missing-evidence",),
    )
    with pytest.raises(ValueError):
        MechanismCell(cell_id="cell", target="C", candidates=(candidate,))


def test_mechanism_cell_rejects_mixed_score_scales_and_splits():
    import pytest
    from awia.mechanism_cell import CandidateScore, EvidenceRef, MechanismCandidate, MechanismCell

    evidence = (
        EvidenceRef("e1", "observation", "unit://e1"),
        EvidenceRef("e2", "model_diagnostic", "unit://e2"),
    )
    candidates = (
        MechanismCandidate("a", "C", ("A",), "linear"),
        MechanismCandidate("b", "C", ("B",), "linear"),
    )
    mixed_metric = MechanismCell(
        cell_id="mixed-metric",
        target="C",
        candidates=candidates,
        evidence=evidence,
        scores=(
            CandidateScore("a", "bic", 10.0, "e1", "validation"),
            CandidateScore("b", "mse", 0.1, "e2", "validation"),
        ),
    )
    with pytest.raises(ValueError):
        _ = mixed_metric.predictive_winner

    mixed_split = MechanismCell(
        cell_id="mixed-split",
        target="C",
        candidates=candidates,
        evidence=evidence,
        scores=(
            CandidateScore("a", "bic", 10.0, "e1", "validation"),
            CandidateScore("b", "bic", 9.0, "e2", "test"),
        ),
    )
    with pytest.raises(ValueError):
        _ = mixed_split.predictive_winner


def test_mechanism_cell_rejects_duplicate_candidate_ids_and_mismatched_targets():
    import pytest
    from awia.mechanism_cell import MechanismCandidate, MechanismCell

    duplicate = MechanismCandidate("same", "C", ("A",), "linear")
    with pytest.raises(ValueError):
        MechanismCell(cell_id="dup", target="C", candidates=(duplicate, duplicate))
    wrong_target = MechanismCandidate("wrong", "D", ("A",), "linear")
    with pytest.raises(ValueError):
        MechanismCell(cell_id="target", target="C", candidates=(wrong_target,))


def test_mechanism_cell_rejects_unknown_evidence_and_candidate_references():
    import pytest
    from awia.mechanism_cell import EvidenceRef, MechanismCandidate, MechanismCell

    with pytest.raises(ValueError):
        EvidenceRef("bad-kind", "guess", "unit://source")
    candidate = MechanismCandidate(
        candidate_id="candidate", target="C", parents=("B",),
        function_family="linear", evidence_ids=("missing-evidence",),
    )
    with pytest.raises(ValueError):
        MechanismCell(cell_id="cell", target="C", candidates=(candidate,))


def test_mechanism_cell_rejects_mixed_score_scales_and_splits():
    import pytest
    from awia.mechanism_cell import CandidateScore, EvidenceRef, MechanismCandidate, MechanismCell

    evidence = (
        EvidenceRef("e1", "observation", "unit://e1"),
        EvidenceRef("e2", "model_diagnostic", "unit://e2"),
    )
    candidates = (
        MechanismCandidate("a", "C", ("A",), "linear"),
        MechanismCandidate("b", "C", ("B",), "linear"),
    )
    mixed_metric = MechanismCell(
        cell_id="mixed-metric", target="C", candidates=candidates, evidence=evidence,
        scores=(
            CandidateScore("a", "bic", 10.0, "e1", "validation"),
            CandidateScore("b", "mse", 0.1, "e2", "validation"),
        ),
    )
    with pytest.raises(ValueError):
        _ = mixed_metric.predictive_winner

    mixed_split = MechanismCell(
        cell_id="mixed-split", target="C", candidates=candidates, evidence=evidence,
        scores=(
            CandidateScore("a", "bic", 10.0, "e1", "validation"),
            CandidateScore("b", "bic", 9.0, "e2", "test"),
        ),
    )
    with pytest.raises(ValueError):
        _ = mixed_split.predictive_winner


def test_mechanism_cell_rejects_duplicate_candidate_ids_and_mismatched_targets():
    import pytest
    from awia.mechanism_cell import MechanismCandidate, MechanismCell

    duplicate = MechanismCandidate("same", "C", ("A",), "linear")
    with pytest.raises(ValueError):
        MechanismCell(cell_id="dup", target="C", candidates=(duplicate, duplicate))
    wrong_target = MechanismCandidate("wrong", "D", ("A",), "linear")
    with pytest.raises(ValueError):
        MechanismCell(cell_id="target", target="C", candidates=(wrong_target,))


def test_mechanism_family_model_keeps_parent_when_only_function_changes():
    from awia.mechanism_models import MechanismFamilyRevisionModel

    stream = generate_stream(
        seed=123, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_nonlinear",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in stream[:500]:
        model.update(sample)
    assert model.function_consensus == "linear"
    for sample in stream[500:]:
        model.update(sample)
    assert model.parent_consensus == "B"
    assert model.function_consensus == "quadratic"
    assert model.parent_revision_count == 0
    assert model.function_revision_count >= 1


def test_mechanism_family_model_detects_parent_change_but_keeps_linear_family():
    from awia.mechanism_models import MechanismFamilyRevisionModel

    stream = generate_stream(
        seed=124, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in stream:
        model.update(sample)
    assert model.parent_consensus == "A"
    assert model.function_consensus == "linear"


def test_mechanism_family_model_preserves_observational_parent_ambiguity():
    from awia.mechanism_models import MechanismFamilyRevisionModel

    stream = generate_stream(
        seed=125, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.0, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in stream:
        model.update(sample)
    assert model.parent_consensus is None
    assert model.function_consensus == "linear"


def test_mechanism_family_revision_patience_confirms_stable_function_change():
    from awia.mechanism_models import MechanismFamilyRevisionModel

    stream = generate_stream(
        seed=321, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_nonlinear",
    )
    model = MechanismFamilyRevisionModel(
        window=100, min_samples=20, ambiguity_delta=2.0, revision_patience=5
    )
    for sample in stream:
        model.update(sample)
    assert model.parent_consensus == "B"
    assert model.function_consensus == "quadratic"
    assert model.confirmed_parent_consensus == "B"
    assert model.confirmed_function_consensus == "quadratic"
    assert model.confirmed_parent_revision_count == 0
    assert model.confirmed_function_revision_count >= 1


def test_mechanism_family_revision_patience_confirms_true_parent_change():
    from awia.mechanism_models import MechanismFamilyRevisionModel

    stream = generate_stream(
        seed=322, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(
        window=100, min_samples=20, ambiguity_delta=2.0, revision_patience=5
    )
    for sample in stream:
        model.update(sample)
    assert model.confirmed_parent_consensus == "A"
    assert model.confirmed_parent_revision_count == 1


def test_mechanism_family_revision_patience_does_not_resolve_observation_equivalence():
    from awia.mechanism_models import MechanismFamilyRevisionModel

    stream = generate_stream(
        seed=323, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.0, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(
        window=100, min_samples=20, ambiguity_delta=2.0, revision_patience=5
    )
    for sample in stream:
        model.update(sample)
    assert model.confirmed_parent_consensus is None


def test_mechanism_family_revision_patience_must_be_positive():
    import pytest
    from awia.mechanism_models import MechanismFamilyRevisionModel

    with pytest.raises(ValueError):
        MechanismFamilyRevisionModel(revision_patience=0)


def test_candidate_coverage_audit_detects_cubic_outside_candidate_grid():
    from awia.mechanism_models import audit_polynomial_candidate_coverage

    stream = generate_stream(
        seed=401, before_change=100, after_change=100, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_cubic",
    )
    audit = audit_polynomial_candidate_coverage(
        stream[100:], "B", bootstrap_samples=300, seed=4
    )
    assert audit.status == "misspecified"
    assert audit.relative_improvement_ci_low > 0.10


def test_candidate_coverage_audit_does_not_flag_covered_quadratic_family():
    from awia.mechanism_models import audit_polynomial_candidate_coverage

    stream = generate_stream(
        seed=402, before_change=100, after_change=100, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_nonlinear",
    )
    audit = audit_polynomial_candidate_coverage(
        stream[100:], "B", bootstrap_samples=300, seed=5
    )
    assert audit.status == "not_detected"


def test_candidate_coverage_audit_requires_independent_validation_samples():
    import pytest
    from awia.mechanism_models import audit_polynomial_candidate_coverage

    stream = generate_stream(
        seed=403, before_change=20, after_change=1, post_change_regime="B_to_C"
    )
    with pytest.raises(ValueError):
        audit_polynomial_candidate_coverage(stream[:20], "B")


def test_candidate_coverage_misspecification_maps_to_causal_status():
    from awia.causal_status import CausalClaimEvidence, assess_causal_claim

    result = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="misspecified",
            candidate_space_exhaustive=True,
            function_space_validated=False,
        )
    )
    assert result.status == "model_misspecified"


def test_interaction_coverage_detects_omitted_product_term():
    from awia.mechanism_models import audit_interaction_coverage

    stream = generate_stream(
        seed=501, before_change=100, after_change=100, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_interaction",
    )
    audit = audit_interaction_coverage(
        stream[100:], bootstrap_samples=300, seed=6
    )
    assert audit.status == "misspecified"
    assert audit.relative_improvement_ci_low > 0.10


def test_interaction_coverage_does_not_flag_no_interaction_control():
    from awia.mechanism_models import audit_interaction_coverage

    stream = generate_stream(
        seed=502, before_change=100, after_change=100, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C",
    )
    audit = audit_interaction_coverage(
        stream[100:], bootstrap_samples=300, seed=7
    )
    assert audit.status == "not_detected"


def test_heteroscedastic_audit_detects_variance_shift():
    from awia.mechanism_models import audit_heteroscedastic_noise

    stream = generate_stream(
        seed=503, before_change=100, after_change=600, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_heteroscedastic",
    )
    audit = audit_heteroscedastic_noise(
        stream[100:], "B", bootstrap_samples=300, confidence_level=1.0 - 0.05 / 4.0, seed=8
    )
    assert audit.status == "misspecified"


def test_heteroscedastic_audit_does_not_flag_homoskedastic_control():
    from awia.mechanism_models import audit_heteroscedastic_noise

    stream = generate_stream(
        seed=504, before_change=100, after_change=600, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C",
    )
    audit = audit_heteroscedastic_noise(
        stream[100:], "B", bootstrap_samples=300, confidence_level=1.0 - 0.05 / 4.0, seed=9
    )
    assert audit.status == "not_detected"


def test_multi_probe_audit_defers_noise_probe_after_mean_misspecification():
    from examples.run_multi_diagnostic_audit import audit_stream

    result = audit_stream(501, "B_to_C_interaction")
    assert result["interaction"] == "misspecified"
    assert result["noise_ran"] is False
    assert result["noise"] == "not_run"
    assert result["overall"] == "misspecified"


def test_multi_probe_audit_runs_noise_probe_when_mean_probes_pass():
    from examples.run_multi_diagnostic_audit import audit_stream

    result = audit_stream(503, "B_to_C_heteroscedastic")
    assert result["polynomial"] == "not_detected"
    assert result["interaction"] == "not_detected"
    assert result["noise_ran"] is True
    assert result["noise"] == "misspecified"


def test_additional_parent_probe_detects_unmodeled_direct_parent():
    from awia.mechanism_models import audit_additional_parent_coverage

    stream = generate_stream(
        seed=601, before_change=100, after_change=600, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_and_A_to_C",
    )
    audit = audit_additional_parent_coverage(
        stream[100:], "B", bootstrap_samples=300,
        confidence_level=1.0 - 0.05 / 4.0, seed=10,
    )
    assert audit.added_parent == "A"
    assert audit.status == "misspecified"
    assert audit.relative_improvement_ci_low > 0.10


def test_additional_parent_probe_does_not_flag_single_parent_control():
    from awia.mechanism_models import audit_additional_parent_coverage

    stream = generate_stream(
        seed=602, before_change=100, after_change=600, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C",
    )
    audit = audit_additional_parent_coverage(
        stream[100:], "B", bootstrap_samples=300,
        confidence_level=1.0 - 0.05 / 4.0, seed=11,
    )
    assert audit.status == "not_detected"


def test_multi_probe_defers_noise_after_an_additional_parent_is_found():
    from examples.run_multi_diagnostic_audit import audit_stream

    result = audit_stream(601, "B_and_A_to_C")
    assert result["additional_parent"] == "misspecified"
    assert result["noise_ran"] is False
    assert result["noise"] == "not_run"
    assert result["overall"] == "misspecified"


def test_noise_distribution_generators_are_seeded_and_distinct():
    def residuals(distribution: str):
        stream = generate_stream(
            seed=710, before_change=1, after_change=5000, noise_std=1.0,
            intervention_probability=0.0, b_noise_std=0.0,
            post_change_regime="B_to_C", noise_distribution=distribution,
        )
        return [sample.c_true - 3.0 * sample.b for sample in stream[1:]]

    laplace_first = residuals("laplace")
    laplace_second = residuals("laplace")
    gaussian = residuals("gaussian")
    assert laplace_first == laplace_second
    assert abs(sum(laplace_first) / len(laplace_first)) < 0.08
    assert abs(sum(gaussian) / len(gaussian)) < 0.08
    laplace_kurtosis = (
        sum(value**4 for value in laplace_first) / len(laplace_first)
    ) / (
        (sum(value**2 for value in laplace_first) / len(laplace_first)) ** 2
    )
    gaussian_kurtosis = (
        sum(value**4 for value in gaussian) / len(gaussian)
    ) / (
        (sum(value**2 for value in gaussian) / len(gaussian)) ** 2
    )
    assert laplace_kurtosis > gaussian_kurtosis + 0.8


def test_student_t3_noise_is_standardized_and_heavy_tailed():
    stream = generate_stream(
        seed=711, before_change=1, after_change=6000, noise_std=1.0,
        intervention_probability=0.0, b_noise_std=0.0,
        post_change_regime="B_to_C", noise_distribution="student_t3",
    )
    residuals = [sample.c_true - 3.0 * sample.b for sample in stream[1:]]
    mean = sum(residuals) / len(residuals)
    variance = sum((value - mean) ** 2 for value in residuals) / len(residuals)
    assert abs(mean) < 0.12
    assert 0.75 < variance < 1.35


def test_multi_probe_accepts_non_gaussian_noise_scenarios():
    from examples.run_multi_diagnostic_audit import audit_stream

    laplace = audit_stream(712, "B_to_C", noise_distribution="laplace")
    student_t = audit_stream(713, "B_to_C", noise_distribution="student_t3")
    assert laplace["parent_unique"] is True
    assert student_t["parent_unique"] is True


def test_robust_noise_scale_probe_rejects_small_sample_input():
    import pytest
    from awia.mechanism_models import audit_heteroscedastic_noise_robust

    stream = generate_stream(
        seed=720, before_change=20, after_change=1, post_change_regime="B_to_C"
    )
    with pytest.raises(ValueError):
        audit_heteroscedastic_noise_robust(stream[:20], "B")


def test_robust_noise_scale_probe_runs_on_student_t3_stream():
    from awia.mechanism_models import audit_heteroscedastic_noise_robust

    stream = generate_stream(
        seed=721, before_change=100, after_change=600, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_heteroscedastic",
        noise_distribution="student_t3",
    )
    audit = audit_heteroscedastic_noise_robust(
        stream[100:], "B", bootstrap_samples=300,
        confidence_level=1.0 - 0.05 / 4.0, seed=12,
    )
    assert audit.train_size == 420
    assert audit.validation_size == 180
    assert audit.status in {"misspecified", "not_detected", "inconclusive"}


def test_skewed_and_contaminated_noise_generators_have_unit_variance():
    def residuals(distribution: str):
        stream = generate_stream(
            seed=730, before_change=1, after_change=8000, noise_std=1.0,
            intervention_probability=0.0, b_noise_std=0.0,
            post_change_regime="B_to_C", noise_distribution=distribution,
        )
        return [sample.c_true - 3.0 * sample.b for sample in stream[1:]]

    skewed = residuals("skewed_exponential")
    contaminated = residuals("contaminated_gaussian")
    for values in (skewed, contaminated):
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        assert abs(mean) < 0.10
        assert 0.82 < variance < 1.18

    skew = (
        sum(value**3 for value in skewed) / len(skewed)
    ) / (
        (sum(value**2 for value in skewed) / len(skewed)) ** 1.5
    )
    tail_rate = sum(abs(value) > 3.0 for value in contaminated) / len(contaminated)
    assert skew > 1.3
    assert tail_rate > 0.01


def test_noise_probe_comparison_accepts_skewed_and_contaminated_streams():
    from examples.run_noise_estimator_comparison import run_one

    skewed = run_one(731, "B_to_C_heteroscedastic", "skewed_exponential")
    contaminated = run_one(732, "B_to_C_heteroscedastic", "contaminated_gaussian")
    assert "robust" in skewed and "gaussian" in skewed
    assert "robust" in contaminated and "gaussian" in contaminated


def test_mechanism_noise_ar1_generates_expected_lag_correlation():
    stream = generate_stream(
        seed=740, before_change=1, after_change=6000, noise_std=1.0,
        intervention_probability=0.0, b_noise_std=0.0,
        post_change_regime="B_to_C", noise_ar1=0.7,
    )
    residuals = [sample.c_true - 3.0 * sample.b for sample in stream[1:]]
    mean = sum(residuals) / len(residuals)
    centered = [value - mean for value in residuals]
    variance = sum(value * value for value in centered) / len(centered)
    lag_covariance = sum(
        centered[index] * centered[index - 1]
        for index in range(1, len(centered))
    ) / (len(centered) - 1)
    assert 0.62 < lag_covariance / variance < 0.78


def test_mechanism_noise_ar1_rejects_invalid_correlation():
    import pytest
    from awia.synthetic import SwitchingCausalWorld

    with pytest.raises(ValueError):
        SwitchingCausalWorld(seed=741, noise_ar1=0.99)


def test_moving_block_bootstrap_preserves_local_sequence():
    import random
    from awia.mechanism_models import _bootstrap_sample_indices

    indices = _bootstrap_sample_indices(random.Random(750), 100, block_size=5)
    assert len(indices) == 100
    for start in range(0, 100, 5):
        block = indices[start:start + 5]
        assert block == list(range(block[0], block[0] + 5))


def test_robust_noise_probe_runs_with_moving_block_bootstrap():
    from awia.mechanism_models import audit_heteroscedastic_noise_robust

    stream = generate_stream(
        seed=751, before_change=100, after_change=600, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_heteroscedastic",
        noise_distribution="student_t3", noise_ar1=0.7,
    )
    audit = audit_heteroscedastic_noise_robust(
        stream[100:], "B", bootstrap_samples=300,
        confidence_level=1.0 - 0.05 / 4.0, seed=13,
        bootstrap_block_size=10,
    )
    assert audit.validation_size == 180
    assert audit.status in {"misspecified", "not_detected", "inconclusive"}
