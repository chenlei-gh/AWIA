"""Run causal-learn FCI on observational and randomized do(A) regimes."""

from __future__ import annotations

import numpy as np
from causallearn.graph.Endpoint import Endpoint
from causallearn.search.ConstraintBased.FCI import fci
from causallearn.utils.cit import CIT

from awia.synthetic import generate_hidden_confounding_records
from awia.causal_status import CausalClaimEvidence, assess_causal_claim


def edge_between(graph, left: str, right: str):
    for edge in graph.get_graph_edges():
        names = {
            edge.get_node1().get_name(),
            edge.get_node2().get_name(),
        }
        if names == {left, right}:
            return edge
    return None


def endpoint_at(edge, node_name: str):
    if edge.get_node1().get_name() == node_name:
        return edge.get_endpoint1()
    if edge.get_node2().get_name() == node_name:
        return edge.get_endpoint2()
    raise ValueError(f"{node_name} is not incident to the edge")


def run_one(seed: int) -> dict[str, bool | int]:
    observational = generate_hidden_confounding_records(
        seed=seed,
        num_samples=1000,
        intervene_a=False,
        u_to_a=1.0,
        u_to_c=2.0,
        a_noise_std=0.25,
        c_noise_std=0.05,
    )
    randomized_a = generate_hidden_confounding_records(
        seed=seed + 10_000,
        num_samples=1000,
        intervene_a=True,
        u_to_a=1.0,
        u_to_c=2.0,
        a_noise_std=0.25,
        c_noise_std=0.05,
    )

    obs_data = np.asarray(
        [[r.observation.a, r.observation.b, r.observation.c] for r in observational],
        dtype=float,
    )
    do_a_data = np.asarray(
        [[r.observation.a, r.observation.b, r.observation.c] for r in randomized_a],
        dtype=float,
    )
    if seed == 0:
        corr = np.corrcoef(obs_data.T)
        ci_test = CIT(obs_data, method="fisherz")
        print("FCI diagnostic: correlation matrix=", np.round(corr, 4).tolist())
        print("FCI diagnostic: Fisher-Z p(A,C)=", float(ci_test(0, 2, [])))
    obs_graph, _ = fci(
        obs_data,
        independence_test_method="fisherz",
        alpha=0.01,
        depth=-1,
        max_path_length=-1,
        verbose=False,
        show_progress=False,
    )
    do_a_graph, _ = fci(
        do_a_data,
        independence_test_method="fisherz",
        alpha=0.01,
        depth=-1,
        max_path_length=-1,
        verbose=False,
        show_progress=False,
        node_names=["A", "B", "C"],
    )

    if seed == 0:
        print("FCI diagnostic: node names=", [node.get_name() for node in obs_graph.get_nodes()])
        print("FCI diagnostic: graph edges=", [str(edge) for edge in obs_graph.get_graph_edges()])
        print("FCI diagnostic: raw graph matrix=", np.asarray(obs_graph.graph).tolist())
    ac = edge_between(obs_graph, "X1", "X3")
    ab = edge_between(obs_graph, "X1", "X2")
    bc = edge_between(obs_graph, "X2", "X3")
    do_a_ac = edge_between(do_a_graph, "X1", "X3")

    circle_circle = (
        ac is not None
        and endpoint_at(ac, "X1") == Endpoint.CIRCLE
        and endpoint_at(ac, "X3") == Endpoint.CIRCLE
    )
    directed_a_to_c = (
        ac is not None
        and endpoint_at(ac, "X1") == Endpoint.TAIL
        and endpoint_at(ac, "X3") == Endpoint.ARROW
    )
    possible_latent = (
        ac is not None
        and "nl" not in {prop.name for prop in ac.properties}
    )
    pag_assessment = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="unknown",
            candidate_space_exhaustive=None,
            function_space_validated=None,
            partial_constraints_identified=circle_circle,
        )
    )
    bic_only_assessment = assess_causal_claim(CausalClaimEvidence())
    return {
        "seed": seed,
        "observational_ac_edge": ac is not None,
        "observational_ac_circle_circle": circle_circle,
        "observational_ac_directed_a_to_c": directed_a_to_c,
        "observational_ac_possible_latent": possible_latent,
        "observational_ab_edge": ab is not None,
        "observational_bc_edge": bc is not None,
        "do_a_ac_edge": do_a_ac is not None,
        "pag_status_partially_identified": pag_assessment.status == "partially_identified",
        "bic_only_status_unidentified": bic_only_assessment.status == "unidentified",
    }


if __name__ == "__main__":
    rows = [run_one(seed) for seed in range(30)]
    rate = lambda key: sum(bool(row[key]) for row in rows) / len(rows)
    print("| seeds | observational A-C adjacency | observational A o-o C | observational possible-latent flag | A-B adjacency | B-C adjacency | do(A) A-C adjacency absent | PAG status partially identified | BIC-only status unidentified |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    print(
        f"| {len(rows)} | {rate('observational_ac_edge'):.2f} | "
        f"{rate('observational_ac_circle_circle'):.2f} | "
        f"{rate('observational_ac_possible_latent'):.2f} | "
        f"{rate('observational_ab_edge'):.2f} | "
        f"{rate('observational_bc_edge'):.2f} | "
        f"{1.0 - rate('do_a_ac_edge'):.2f} | "
        f"{rate('pag_status_partially_identified'):.2f} | "
        f"{rate('bic_only_status_unidentified'):.2f} |"
    )

    if rate("observational_ac_edge") < 0.9:
        raise SystemExit("FCI failed to recover the strong A-C adjacency in the observational condition")
    if rate("observational_ac_directed_a_to_c") > 0.1:
        raise SystemExit("FCI over-oriented A -> C in a two-variable confounding ambiguity")
    if 1.0 - rate("do_a_ac_edge") < 0.9:
        raise SystemExit("FCI did not remove A-C adjacency in the randomized do(A) condition")
    if rate("pag_status_partially_identified") < 0.9:
        raise SystemExit("PAG constraints were not preserved as partially identified")
    if rate("bic_only_status_unidentified") < 0.9:
        raise SystemExit("A BIC-only predictive result was incorrectly promoted to a causal claim")
