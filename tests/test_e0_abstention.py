import pytest
from awia.e0_abstention import E0Prediction, score_abstention


def test_perfect_selective_predictions_report_separate_metrics():
    result = score_abstention([
        E0Prediction("a", True, "rule-A", "rule-A"),
        E0Prediction("b", True, "rule-B", "rule-B"),
        E0Prediction("c", False, None, None),
        E0Prediction("d", False, None, None),
    ])
    assert result.coverage == 0.5
    assert result.selective_accuracy == 1.0
    assert result.correct_identification_rate == 1.0
    assert result.appropriate_abstention_rate == 1.0
    assert result.false_confident_rate == 0.0
    assert result.unnecessary_abstention_rate == 0.0


def test_confident_guess_on_nonidentifiable_task_is_counted_as_false_confidence():
    result = score_abstention([
        E0Prediction("a", False, "rule-A", None),
        E0Prediction("b", False, None, None),
    ])
    assert result.false_confident_answers == 1
    assert result.false_confident_rate == 0.5
    assert result.appropriate_abstention_rate == 0.5


def test_abstaining_on_identifiable_task_is_unnecessary_abstention():
    result = score_abstention([E0Prediction("a", True, None, "rule-A")])
    assert result.unnecessary_abstentions == 1
    assert result.unnecessary_abstention_rate == 1.0
    assert result.correct_identification_rate == 0.0


def test_wrong_identifiable_answer_reduces_accuracy():
    result = score_abstention([E0Prediction("a", True, "rule-B", "rule-A")])
    assert result.correct_identifications == 0
    assert result.selective_accuracy == 0.0


def test_empty_prediction_set_is_rejected():
    with pytest.raises(ValueError):
        score_abstention([])


def test_duplicate_task_ids_are_rejected():
    with pytest.raises(ValueError):
        score_abstention([E0Prediction("a", True, "x", "x"),
                          E0Prediction("a", True, "x", "x")])


def test_identifiable_task_requires_ground_truth_label():
    with pytest.raises(ValueError):
        score_abstention([E0Prediction("a", True, "x", None)])


def test_nonidentifiable_task_must_not_have_unique_truth_label():
    with pytest.raises(ValueError):
        score_abstention([E0Prediction("a", False, None, "x")])


def test_zero_denominator_metrics_are_none_not_zero():
    result = score_abstention([E0Prediction("a", True, "x", "x")])
    assert result.appropriate_abstention_rate is None
    assert result.false_confident_rate is None


def test_prediction_labels_cannot_be_empty_strings():
    with pytest.raises(ValueError):
        score_abstention([E0Prediction("a", True, "", "x")])
