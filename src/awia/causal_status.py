"""Evidence-gated causal claim statuses.

This module does not discover causal structure. It prevents a predictive
model-selection result from being promoted to a causal claim unless the
required assumptions and identification evidence are explicitly recorded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


ModelAdequacy = Literal["adequate", "unknown", "misspecified"]
CausalStatus = Literal[
    "identified",
    "partially_identified",
    "unidentified",
    "model_misspecified",
]


@dataclass(frozen=True)
class CausalClaimEvidence:
    """Auditable evidence and assumptions for one causal claim.

    A caller must not set these flags merely because one candidate has the
    best predictive score. They summarize independent diagnostics, explicit
    assumptions, or an identification procedure such as an appropriate PAG
    analysis or a verified randomized intervention.
    """

    model_adequacy: ModelAdequacy = "unknown"
    candidate_space_exhaustive: bool | None = None
    function_space_validated: bool | None = None
    unique_claim_identified: bool = False
    partial_constraints_identified: bool = False
    causal_sufficiency_validated: bool = False
    randomized_intervention_verified: bool = False
    intervention_compliance_verified: bool = False


@dataclass(frozen=True)
class CausalAssessment:
    status: CausalStatus
    rationale: str


def assess_causal_claim(evidence: CausalClaimEvidence) -> CausalAssessment:
    """Assign a conservative status without inferring assumptions from BIC.

    Identification requires (a) adequate and validated model coverage,
    (b) a unique claim across compatible causal models, and (c) either
    validated causal-sufficiency assumptions or a verified randomized
    intervention with verified treatment compliance.
    """
    if evidence.model_adequacy == "misspecified":
        return CausalAssessment(
            "model_misspecified",
            "Model adequacy diagnostics reject the current mechanism family.",
        )
    if evidence.candidate_space_exhaustive is False:
        return CausalAssessment(
            "model_misspecified",
            "The candidate mechanism space is known to omit plausible explanations.",
        )
    if evidence.function_space_validated is False:
        return CausalAssessment(
            "model_misspecified",
            "The function family has not represented the observed mechanism adequately.",
        )

    model_coverage_validated = (
        evidence.model_adequacy == "adequate"
        and evidence.candidate_space_exhaustive is True
        and evidence.function_space_validated is True
    )
    causal_identification_basis = (
        evidence.causal_sufficiency_validated
        or (
            evidence.randomized_intervention_verified
            and evidence.intervention_compliance_verified
        )
    )

    if (
        model_coverage_validated
        and causal_identification_basis
        and evidence.unique_claim_identified
    ):
        return CausalAssessment(
            "identified",
            "The claim is unique under validated model coverage and recorded identification conditions.",
        )

    if evidence.partial_constraints_identified:
        return CausalAssessment(
            "partially_identified",
            "Some causal constraints are supported, but the target claim is not uniquely identified.",
        )

    return CausalAssessment(
        "unidentified",
        "Available evidence does not uniquely identify the causal claim.",
    )
