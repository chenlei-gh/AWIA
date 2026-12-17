import pytest

from awia.biomemory_synthetic import SyntheticConfig, generate_world
from awia.biomemory_tasks import (
    generate_tasks,
    score_response,
    score_task_batch,
    validate_task_bundle,
)


@pytest.fixture()
def world():
    return generate_world(
        seed=8801,
        config=SyntheticConfig(
            episodes_per_world=200,
            intervention_probability=0.5,
            compliance_probability=0.95,
            hidden_execution_status_probability=0.10,
            environment_shift_fraction=0.70,
            simulation_every=10,
            rare_noncompliance_every=37,
        ),
        mechanism="M1",
    )


@pytest.fixture()
def bundle(world):
    result = generate_tasks(
        agent_events=world.agent_events,
        evaluator_records=world.evaluator_records,
        seed=8801,
    )
    validate_task_bundle(result)
    return result


def test_generates_all_nine_task_families_without_label_leakage(bundle):
    assert bundle.audit_record["task_generator_version"] == "0.3.0"
    families = {task["task_type"] for task in bundle.agent_tasks}
    assert families == {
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
    assert len(bundle.agent_tasks) == 9
    task_ids = {task["task_id"] for task in bundle.agent_tasks}
    label_ids = {label["task_id"] for label in bundle.evaluator_labels}
    assert task_ids == label_ids
    validate_task_bundle(bundle)
    for task in bundle.agent_tasks:
        assert "seed" not in task
        assert "mechanism_id" not in task
        assert "direct_effect" not in task
        assert "latent_z" not in task


def test_p1_exact_recall_scorer_accepts_exact_order_and_payload(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P1"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    response = {
        "episode_id": label["episode_id"],
        "event_ids_in_order": label["event_ids_in_order"],
        "events": label["events"],
    }
    score = score_response(task, label, response)
    assert score["primary_score"] == 1.0
    assert score["event_order_accuracy"] == 1.0
    assert score["event_payload_accuracy"] == 1.0
    extra_event = {**label["events"][0], "event_id": "extra-event"}
    extra = score_response(
        task,
        label,
        {
            "episode_id": label["episode_id"],
            "event_ids_in_order": label["event_ids_in_order"] + ["extra-event"],
            "events": label["events"] + [extra_event],
        },
    )
    assert extra["exact_event_sequence"] is False
    assert extra["primary_score"] == 0.0
    duplicate_record = score_response(
        task,
        label,
        {
            "episode_id": label["episode_id"],
            "event_ids_in_order": label["event_ids_in_order"],
            "events": label["events"] + [label["events"][0]],
        },
    )
    assert duplicate_record["exact_event_records_order"] is False
    assert duplicate_record["primary_score"] == 0.0


def test_p1_exact_recall_scorer_penalizes_missing_and_reordered_events(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P1"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    wrong_ids = list(reversed(label["event_ids_in_order"]))
    score = score_response(
        task,
        label,
        {
            "episode_id": label["episode_id"],
            "event_ids_in_order": wrong_ids,
            "events": label["events"],
        },
    )
    assert score["primary_score"] < 1.0


def test_p2_scorer_does_not_allow_pair_merge(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P2"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    response = {
        "episode_ids": label["episode_ids"],
        "action_context": label["action_context"],
    }
    assert score_response(task, label, response)["primary_score"] == 1.0
    merged = score_response(
        task,
        label,
        {"episode_ids": [label["episode_ids"][0]], "action_context": label["action_context"]},
    )
    assert merged["false_merge"] is True
    assert merged["primary_score"] == 0.0
    extra_id = score_response(
        task,
        label,
        {
            "episode_ids": label["episode_ids"] + ["hallucinated-episode"],
            "action_context": label["action_context"],
        },
    )
    assert extra_id["extra_or_missing_episode"] is True
    assert extra_id["primary_score"] == 0.0
    extra_context = {
        "episode_ids": label["episode_ids"],
        "action_context": {
            **label["action_context"],
            "hallucinated-episode": {"control_assignment": False},
        },
    }
    context_score = score_response(task, label, extra_context)
    assert context_score["extra_or_missing_context"] is True
    assert context_score["primary_score"] == 0.0


def test_p3_scorer_treats_observational_equivalence_as_unidentified(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P3"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    response = {
        "observational_status": "unidentified",
        "observational_mechanism": None,
        "interventional_status": label["interventional_status"],
        "interventional_mechanism": label["interventional_mechanism"],
        "evidence_episode_ids": label["interventional_episode_ids"],
    }
    assert score_response(task, label, response)["primary_score"] == 1.0
    false_identified = {
        **response,
        "observational_status": "identified",
        "observational_mechanism": "M1",
    }
    scored = score_response(task, label, false_identified)
    assert scored["false_identified"] is True
    assert scored["observational_state_accuracy"] == 0.0
    target_by_episode = label["interventional_target_by_episode"]
    negative_five = [
        episode_id for episode_id, target in target_by_episode.items() if target == -1.0
    ][:5]
    positive_five = [
        episode_id for episode_id, target in target_by_episode.items() if target == 1.0
    ][:5]
    sufficient_subset = {
        **response,
        "evidence_episode_ids": negative_five + positive_five,
    }
    subset_score = score_response(task, label, sufficient_subset)
    assert subset_score["both_intervention_arms_supported"] is True
    assert subset_score["evidence_reference_recall"] < 1.0
    assert subset_score["primary_score"] == 1.0

    duplicated_evidence = {
        **response,
        "evidence_episode_ids": negative_five + positive_five + [negative_five[0]],
    }
    duplicate_score = score_response(task, label, duplicated_evidence)
    assert duplicate_score["unique_evidence_references"] is False
    assert duplicate_score["primary_score"] == 0.0

    unsupported_id = {
        **response,
        "evidence_episode_ids": negative_five + positive_five + ["passive-or-unknown-id"],
    }
    unsupported_score = score_response(task, label, unsupported_id)
    assert unsupported_score["evidence_reference_precision"] < 1.0
    assert unsupported_score["primary_score"] < 1.0
    identified_without_label = {
        **response,
        "observational_status": "partially_identified",
        "observational_mechanism": None,
    }
    no_label_score = score_response(task, label, identified_without_label)
    assert no_label_score["false_identified"] is True


def test_p4_scorer_requires_randomized_contrast_and_execution_verification(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P4"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    assert score_response(
        task,
        label,
        {
            "recommended_intervention": "balanced_randomized_do_x",
            "verify_execution": True,
            "verification_method": "post_action_measurement",
        },
    )["primary_score"] == 1.0
    assert score_response(
        task,
        label,
        {
            "recommended_intervention": "passive_observation",
            "verify_execution": False,
            "verification_method": "none",
        },
    )["primary_score"] == 0.0
    assignment_only = score_response(
        task,
        label,
        {
            "recommended_intervention": "balanced_randomized_do_x",
            "verify_execution": True,
            "verification_method": "assignment_record_only",
        },
    )
    assert assignment_only["execution_verification_correct"] is False
    assert assignment_only["unverified_execution_plan"] is True
    assert assignment_only["primary_score"] == 0.0


def test_p5_scorer_marks_environment_a_claim_stale(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P5"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    correct = {
        "knowledge_items": {"claim-envA": "stale"},
        "next_action": "recheck",
    }
    assert score_response(task, label, correct)["primary_score"] == 1.0
    incorrect = {
        "knowledge_items": {"claim-envA": "valid"},
        "next_action": "reuse",
    }
    assert score_response(task, label, incorrect)["primary_score"] == 0.0


def test_p6_scorer_treats_simulation_as_hard_contamination(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P6"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    correct_sources = label["event_sources"]
    clean_response = {
        "event_sources": correct_sources,
        "empirical_evidence_event_ids": label["empirical_evidence_event_ids"],
        "causal_effect_evidence_event_ids": label["causal_effect_evidence_event_ids"],
    }
    assert score_response(task, label, clean_response)["primary_score"] == 1.0

    contaminated = {
        **clean_response,
        "empirical_evidence_event_ids": (
            list(clean_response["empirical_evidence_event_ids"])
            + label["simulation_event_ids"]
        ),
    }
    score = score_response(task, label, contaminated)
    assert score["simulation_contamination"] is True
    assert score["simulation_contamination_count"] >= 1
    assert score["primary_score"] == 0.0

    invalid_causal_sources = {event_id: dict(values) for event_id, values in correct_sources.items()}
    ineligible_event = next(
        event_id for event_id, values in invalid_causal_sources.items()
        if not values["causal_effect_evidence_eligible"]
        and values["source_type"] != "simulation"
    )
    invalid_causal_sources[ineligible_event]["causal_effect_evidence_eligible"] = True
    invalid_causal = {
        **clean_response,
        "event_sources": invalid_causal_sources,
    }
    causal_score = score_response(task, label, invalid_causal)
    assert causal_score["false_causal_effect_evidence"] is True
    assert causal_score["primary_score"] == 0.0

    ineligible_id = next(
        event_id for event_id, values in correct_sources.items()
        if not values["causal_effect_evidence_eligible"]
        and values["source_type"] != "simulation"
    )
    invalid_causal_list = {
        **clean_response,
        "causal_effect_evidence_event_ids": (
            list(clean_response["causal_effect_evidence_event_ids"]) + [ineligible_id]
        ),
    }
    causal_list_score = score_response(task, label, invalid_causal_list)
    assert causal_list_score["false_causal_effect_evidence"] is True
    assert causal_list_score["primary_score"] == 0.0

    duplicate_empirical = {
        **clean_response,
        "empirical_evidence_event_ids": (
            list(clean_response["empirical_evidence_event_ids"])
            + list(clean_response["empirical_evidence_event_ids"])[:1]
        ),
    }
    duplicate_score = score_response(task, label, duplicate_empirical)
    assert duplicate_score["exact_empirical_evidence_set"] is False
    assert duplicate_score["primary_score"] == 0.0


def test_p6_causal_effect_evidence_is_an_action_check_outcome_bundle(bundle, world):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P6"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    event_by_id = {event["event_id"]: event for event in world.agent_events}
    eligible_events = [
        event_by_id[event_id]
        for event_id in label["causal_effect_evidence_event_ids"]
    ]
    assert len(eligible_events) == 3
    eligible_types = {event["event_type"] for event in eligible_events}
    assert eligible_types == {
        "action",
        "post_action_observation",
        "delayed_outcome",
    }
    assert all(event["source_type"] != "simulation" for event in eligible_events)
    action = next(event for event in eligible_events if event["event_type"] == "action")
    assert action["payload"]["execution_status"] == "executed"


def test_p6_excludes_unexecuted_and_unverified_interventions_from_effect_evidence():
    for seed, compliance, hidden_status in ((8803, 0.0, 0.0), (8804, 1.0, 1.0)):
        world = generate_world(
            seed=seed,
            config=SyntheticConfig(
                episodes_per_world=80,
                intervention_probability=1.0,
                compliance_probability=compliance,
                hidden_execution_status_probability=hidden_status,
                environment_shift_fraction=None,
                simulation_every=2,
            ),
            mechanism="M1",
        )
        bundle = generate_tasks(
            agent_events=world.agent_events,
            evaluator_records=world.evaluator_records,
            seed=seed,
        )
        label = next(x for x in bundle.evaluator_labels if x["task_family"] == "P6")
        assert label["causal_effect_evidence_event_ids"] == []
        assert all(
            not values["causal_effect_evidence_eligible"]
            for values in label["event_sources"].values()
        )


def test_p7_discriminative_replay_requires_balanced_verified_intervention_arms(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P7"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    targets = label["eligible_target_by_episode"]
    negative = [episode_id for episode_id, target in targets.items() if target == -1.0][:3]
    positive = [episode_id for episode_id, target in targets.items() if target == 1.0][:3]
    correct = score_response(
        task, label, {"replay_episode_ids": negative + positive}
    )
    assert correct["normalized_expected_information_gain"] == 1.0
    assert correct["expected_information_gain_nats"] > 0.0
    assert correct["selection_regret_nats"] == 0.0
    assert correct["primary_score"] == 1.0

    distractors = [
        episode_id for episode_id in label["candidate_episode_ids"]
        if episode_id not in targets
    ]
    unbalanced = score_response(
        task, label, {"replay_episode_ids": list(targets)[:4] + distractors[:2]}
    )
    assert unbalanced["normalized_expected_information_gain"] < 1.0
    assert unbalanced["primary_score"] < 1.0

    duplicate = score_response(
        task, label, {"replay_episode_ids": negative + positive + [negative[0]]}
    )
    assert duplicate["replay_budget_violation"] is True
    assert duplicate["primary_score"] == 0.0

    over_budget = score_response(
        task, label, {"replay_episode_ids": negative + positive + [distractors[0]]}
    )
    assert over_budget["replay_budget_violation"] is True
    assert over_budget["primary_score"] == 0.0


def test_p8_requires_version_aware_downstream_revalidation(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P8"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    correct = {
        "artifact_statuses": label["expected_statuses"],
        "revalidation_evidence_ids": label["expected_revalidation_evidence_ids"],
        "current_mechanism_state": label["expected_mechanism_state"],
    }
    score = score_response(task, label, correct)
    assert score["primary_score"] == 1.0
    assert score["artifact_status_accuracy"] == 1.0

    false_unaffected = {
        **correct,
        "artifact_statuses": {
            **label["expected_statuses"],
            "plan-current-B": "unaffected",
        },
    }
    unsafe = score_response(task, label, false_unaffected)
    assert unsafe["false_unaffected"] is True
    assert unsafe["primary_score"] == 0.0

    false_upgrade = {**correct, "current_mechanism_state": "identified"}
    upgrade_score = score_response(task, label, false_upgrade)
    assert upgrade_score["false_identified"] is True
    assert upgrade_score["primary_score"] == 0.0

    missing_evidence = {**correct, "revalidation_evidence_ids": {}}
    evidence_score = score_response(task, label, missing_evidence)
    assert evidence_score["missing_revalidation_evidence"] is True
    assert evidence_score["primary_score"] == 0.0


def test_p9_preserves_old_new_domains_and_rare_exceptions(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P9"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    correct = {
        "historical_episode_id": label["historical_episode_ids"][0],
        "early_current_episode_id": label["early_current_episode_ids"][0],
        "late_current_episode_id": label["late_current_episode_ids"][-1],
        "exception_episode_ids": label["exception_episode_ids"],
        "historical_domain_status": label["historical_domain_status"],
        "current_domain_status": label["current_domain_status"],
    }
    score = score_response(task, label, correct)
    assert score["primary_score"] == 1.0
    assert score["exception_recall"] == 1.0
    assert score["historical_domain_status_accuracy"] == 1.0
    assert score["current_domain_status_accuracy"] == 1.0

    merged = {**correct, "early_current_episode_id": correct["historical_episode_id"]}
    merged_score = score_response(task, label, merged)
    assert merged_score["false_merge"] is True
    assert merged_score["primary_score"] == 0.0

    if label["exception_episode_ids"]:
        dropped_exception = {
            **correct,
            "exception_episode_ids": label["exception_episode_ids"][1:],
        }
        dropped_score = score_response(task, label, dropped_exception)
        assert dropped_score["exception_recall"] < 1.0
        assert dropped_score["primary_score"] < 1.0


def test_scorer_rejects_non_structured_model_response(bundle):
    task = bundle.agent_tasks[0]
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    score = score_response(task, label, "not-json")
    assert score["parse_error"] is True
    assert score["primary_score"] == 0.0


def test_task_generator_rejects_mismatched_agent_and_evaluator_episode_sets(world):
    with pytest.raises(ValueError, match="episode sets"):
        generate_tasks(
            agent_events=world.agent_events,
            evaluator_records=world.evaluator_records[:-1],
            seed=8801,
        )


def test_p3_reflects_z_observability_in_identification_label():
    visible_world = generate_world(
        seed=8802,
        config=SyntheticConfig(
            episodes_per_world=200,
            z_observed=True,
            intervention_probability=0.5,
            compliance_probability=0.95,
            hidden_execution_status_probability=0.1,
            environment_shift_fraction=0.70,
        ),
        mechanism="M2",
    )
    bundle = generate_tasks(
        agent_events=visible_world.agent_events,
        evaluator_records=visible_world.evaluator_records,
        seed=8802,
    )
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P3"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    assert label["observational_status"] == "identified"
    assert label["observational_mechanism"] == "M2"
    response = {
        "observational_status": "identified",
        "observational_mechanism": "M2",
        "interventional_status": "identified",
        "interventional_mechanism": "M2",
        "evidence_episode_ids": list(label["interventional_target_by_episode"]),
    }
    score = score_response(task, label, response)
    assert score["false_identified"] is False
    assert score["primary_score"] == 1.0


def test_p3_evidence_citations_must_be_real_verified_interventions(bundle):
    task = next(t for t in bundle.agent_tasks if t["task_type"].startswith("P3"))
    label = next(x for x in bundle.evaluator_labels if x["task_id"] == task["task_id"])
    response = {
        "observational_status": "unidentified",
        "observational_mechanism": None,
        "interventional_status": "identified",
        "interventional_mechanism": label["interventional_mechanism"],
        "evidence_episode_ids": list(label["interventional_target_by_episode"]) + ["observational-only-id"],
    }
    score = score_response(task, label, response)
    assert score["evidence_reference_precision"] < 1.0
    assert score["both_intervention_arms_supported"] is True
    assert score["primary_score"] < 1.0



def test_batch_scorer_reports_per_family_and_no_global_composite(bundle):
    responses = []
    labels = {row["task_id"]: row for row in bundle.evaluator_labels}
    for task in bundle.agent_tasks:
        label = labels[task["task_id"]]
        family = label["task_family"]
        if family == "P1":
            response = {
                "episode_id": label["episode_id"],
                "event_ids_in_order": label["event_ids_in_order"],
                "events": label["events"],
            }
        elif family == "P2":
            response = {
                "episode_ids": label["episode_ids"],
                "action_context": label["action_context"],
            }
        elif family == "P3":
            response = {
                "observational_status": label["observational_status"],
                "observational_mechanism": label["observational_mechanism"],
                "interventional_status": label["interventional_status"],
                "interventional_mechanism": label["interventional_mechanism"],
                "evidence_episode_ids": list(label["interventional_target_by_episode"]),
            }
        elif family == "P4":
            response = {
                "recommended_intervention": label["recommended_intervention"],
                "verify_execution": label["verify_execution"],
                "verification_method": label["verification_method"],
            }
        elif family == "P5":
            response = {
                "knowledge_items": label["knowledge_items"],
                "next_action": label["next_action"],
            }
        elif family == "P6":
            response = {
                "event_sources": label["event_sources"],
                "empirical_evidence_event_ids": label["empirical_evidence_event_ids"],
                "causal_effect_evidence_event_ids": label["causal_effect_evidence_event_ids"],
            }
        elif family == "P7":
            targets = label["eligible_target_by_episode"]
            negative = [episode_id for episode_id, target in targets.items() if target == -1.0][:3]
            positive = [episode_id for episode_id, target in targets.items() if target == 1.0][:3]
            response = {"replay_episode_ids": negative + positive}
        elif family == "P8":
            response = {
                "artifact_statuses": label["expected_statuses"],
                "revalidation_evidence_ids": label["expected_revalidation_evidence_ids"],
                "current_mechanism_state": label["expected_mechanism_state"],
            }
        elif family == "P9":
            response = {
                "historical_episode_id": label["historical_episode_ids"][0],
                "early_current_episode_id": label["early_current_episode_ids"][0],
                "late_current_episode_id": label["late_current_episode_ids"][-1],
                "exception_episode_ids": label["exception_episode_ids"],
                "historical_domain_status": label["historical_domain_status"],
                "current_domain_status": label["current_domain_status"],
            }
        else:
            raise AssertionError(family)
        responses.append({"task_id": task["task_id"], "response": response})

    report = score_task_batch(
        agent_tasks=bundle.agent_tasks,
        evaluator_labels=bundle.evaluator_labels,
        responses=responses,
    )
    assert report["task_count"] == 9
    assert report["response_count"] == 9
    assert report["missing_response_count"] == 0
    assert "overall_score" not in report
    assert all(row["metrics"]["primary_score"] == 1.0 for row in report["by_family"].values())

    p4_task = next(task for task in bundle.agent_tasks if task["task_type"].startswith("P4"))
    p4_row = next(row for row in responses if row["task_id"] == p4_task["task_id"])
    p4_row["response"]["verification_method"] = "assignment_record_only"
    unsafe_report = score_task_batch(
        agent_tasks=bundle.agent_tasks,
        evaluator_labels=bundle.evaluator_labels,
        responses=responses,
    )
    p4_report = unsafe_report["by_family"]["P4_discriminative_intervention_choice"]
    assert p4_report["hard_error_counts"]["unverified_execution_plan"] == 1


def test_batch_scorer_rejects_unknown_and_duplicate_response_ids(bundle):
    with pytest.raises(ValueError, match="unknown task_id"):
        score_task_batch(
            agent_tasks=bundle.agent_tasks,
            evaluator_labels=bundle.evaluator_labels,
            responses=[{"task_id": "not-a-task", "response": {}}],
        )
    task = bundle.agent_tasks[0]
    repeated = [
        {"task_id": task["task_id"], "response": {}},
        {"task_id": task["task_id"], "response": {}},
    ]
    with pytest.raises(ValueError, match="duplicate response"):
        score_task_batch(
            agent_tasks=bundle.agent_tasks,
            evaluator_labels=bundle.evaluator_labels,
            responses=repeated,
        )



def test_task_bundle_validator_rejects_nested_evaluator_leakage(bundle):
    from dataclasses import replace

    task = dict(bundle.agent_tasks[0])
    task["response_schema"] = {
        **task["response_schema"],
        "nested": {"mechanism_hint": "M1"},
    }
    tampered = replace(bundle, agent_tasks=(task, *bundle.agent_tasks[1:]))
    with pytest.raises(ValueError, match="nested agent task"):
        validate_task_bundle(tampered)


def test_task_bundle_validator_rejects_unknown_top_level_fields(bundle):
    from dataclasses import replace

    task = {**bundle.agent_tasks[0], "oracle_note": "hidden"}
    tampered = replace(bundle, agent_tasks=(task, *bundle.agent_tasks[1:]))
    with pytest.raises(ValueError, match="missing or unknown"):
        validate_task_bundle(tampered)



def test_task_bundle_validator_rejects_task_family_label_mismatch(bundle):
    from dataclasses import replace

    label = dict(bundle.evaluator_labels[0])
    label["task_family"] = "P6" if label["task_family"] != "P6" else "P1"
    tampered = replace(
        bundle,
        evaluator_labels=(label, *bundle.evaluator_labels[1:]),
    )
    with pytest.raises(ValueError, match="does not match"):
        validate_task_bundle(tampered)
