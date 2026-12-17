"""Typed, evidence-linked mechanism-cell data structures.

This module stores candidate mechanism specifications and their evidence.
It deliberately does not infer causal direction, assign posterior
probabilities, or promote a predictive score to a causal identification claim.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Literal

from .causal_status import CausalAssessment


EvidenceKind = Literal[
    "observation",
    "intervention_assignment",
    "intervention_received",
    "measurement_diagnostic",
    "model_diagnostic",
    "environment_context",
    "external_reference",
]
FunctionFamily = Literal[
    "linear",
    "quadratic",
    "polynomial",
    "nonparametric",
    "unknown",
]
ScoreMetric = Literal["bic", "negative_log_likelihood", "mse", "rmse"]


@dataclass(frozen=True)
class EvidenceRef:
    """Pointer and semantic type for evidence stored outside the cell."""

    evidence_id: str
    kind: EvidenceKind
    source: str
    environment_id: str | None = None
    experiment_id: str | None = None
    assumptions: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.evidence_id.strip():
            raise ValueError("evidence_id must be non-empty")
        if not self.source.strip():
            raise ValueError("evidence source must be non-empty")


@dataclass(frozen=True)
class MechanismCandidate:
    """One candidate mechanism; parent set and function family are separate."""

    candidate_id: str
    target: str
    parents: tuple[str, ...]
    function_family: FunctionFamily
    parameters: tuple[tuple[str, float], ...] = ()
    noise_model: str = "unspecified"
    environment_scope: tuple[str, ...] = ()
    version: int = 1
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.candidate_id.strip() or not self.target.strip():
            raise ValueError("candidate_id and target must be non-empty")
        if self.target in self.parents:
            raise ValueError("target cannot be its own parent")
        if len(set(self.parents)) != len(self.parents):
            raise ValueError("parent variables must be unique")
        if any(not parent.strip() for parent in self.parents):
            raise ValueError("parent variable names must be non-empty")
        parameter_names = [name for name, _ in self.parameters]
        if len(set(parameter_names)) != len(parameter_names):
            raise ValueError("parameter names must be unique")
        if any(not name.strip() for name in parameter_names):
            raise ValueError("parameter names must be non-empty")
        if any(not math.isfinite(value) for _, value in self.parameters):
            raise ValueError("mechanism parameters must be finite")
        if self.version < 1:
            raise ValueError("candidate version must be positive")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("candidate evidence references must be unique")


@dataclass(frozen=True)
class CandidateScore:
    """Predictive/model-selection score, not a causal identification result."""

    candidate_id: str
    metric: ScoreMetric
    value: float
    evidence_id: str
    evaluation_split: str

    def __post_init__(self) -> None:
        if not self.candidate_id.strip() or not self.evidence_id.strip():
            raise ValueError("score candidate and evidence references must be non-empty")
        if not self.evaluation_split.strip():
            raise ValueError("evaluation_split must be non-empty")
        if not math.isfinite(self.value):
            raise ValueError("candidate score must be finite")


@dataclass(frozen=True)
class MechanismCell:
    """Versioned candidate set with evidence and a separate causal assessment."""

    cell_id: str
    target: str
    candidates: tuple[MechanismCandidate, ...] = ()
    scores: tuple[CandidateScore, ...] = ()
    evidence: tuple[EvidenceRef, ...] = ()
    selected_candidate_id: str | None = None
    assessment: CausalAssessment = field(
        default_factory=lambda: CausalAssessment(
            "unidentified",
            "No causal identification assessment has been supplied.",
        )
    )
    revision: int = 1

    def __post_init__(self) -> None:
        if not self.cell_id.strip() or not self.target.strip():
            raise ValueError("cell_id and target must be non-empty")
        if self.revision < 1:
            raise ValueError("cell revision must be positive")

        candidate_ids = [candidate.candidate_id for candidate in self.candidates]
        if len(set(candidate_ids)) != len(candidate_ids):
            raise ValueError("candidate IDs must be unique within a cell")
        if any(candidate.target != self.target for candidate in self.candidates):
            raise ValueError("all candidates in a cell must share the cell target")

        evidence_ids = [item.evidence_id for item in self.evidence]
        if len(set(evidence_ids)) != len(evidence_ids):
            raise ValueError("evidence IDs must be unique within a cell")
        evidence_id_set = set(evidence_ids)

        for candidate in self.candidates:
            missing = set(candidate.evidence_ids) - evidence_id_set
            if missing:
                raise ValueError(f"candidate references unknown evidence: {sorted(missing)}")

        for score in self.scores:
            if score.candidate_id not in set(candidate_ids):
                raise ValueError("score references an unknown candidate")
            if score.evidence_id not in evidence_id_set:
                raise ValueError("score references unknown evidence")

        if (
            self.selected_candidate_id is not None
            and self.selected_candidate_id not in set(candidate_ids)
        ):
            raise ValueError("selected_candidate_id must refer to a candidate in the cell")

    @property
    def predictive_winner(self) -> str | None:
        """Return the lowest BIC or loss score, without changing causal status.

        This convenience property is intentionally limited to comparable
        score metrics within the cell. Callers should not compare unlike
        metrics or evaluation splits as if they shared a common scale.
        """
        comparable = [
            score
            for score in self.scores
            if score.metric in {"bic", "negative_log_likelihood", "mse", "rmse"}
        ]
        if not comparable:
            return None
        metrics = {score.metric for score in comparable}
        splits = {score.evaluation_split for score in comparable}
        if len(metrics) != 1 or len(splits) != 1:
            raise ValueError("predictive_winner requires one metric and one evaluation split")
        return min(comparable, key=lambda score: score.value).candidate_id
