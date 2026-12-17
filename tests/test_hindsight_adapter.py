from __future__ import annotations

import asyncio
import json

from awia.biomemory_synthetic import SyntheticConfig, generate_world
from awia.hindsight_adapter import (
    bank_id_for_world,
    build_retain_items,
    causal_effect_evidence_candidates,
    empirical_evidence_event_ids,
    ensure_world_bank,
    fetch_exact_episode_events,
    retain_events,
    retain_events_streaming,
    recall_memories,
    validate_observation_sources,
)


def _world(*, simulation_every: int = 10):
    return generate_world(
        seed=74021,
        config=SyntheticConfig(
            episodes_per_world=80,
            intervention_probability=1.0,
            compliance_probability=1.0,
            hidden_execution_status_probability=0.0,
            environment_shift_fraction=None,
            simulation_every=simulation_every,
        ),
        mechanism="M1",
    )


def test_retain_mapping_is_lossless_and_uses_stable_per_event_documents():
    world = _world()
    items = build_retain_items(world.agent_events)
    assert len(items) == len(world.agent_events)
    assert len({item["document_id"] for item in items}) == len(items)
    assert all(item["observation_scopes"] == "shared" for item in items)
    assert all(all(isinstance(v, str) for v in item["metadata"].values()) for item in items)

    source_by_id = {event["event_id"]: event for event in world.agent_events}
    for item in items:
        source = source_by_id[item["document_id"]]
        assert json.loads(item["content"]) == source
        assert item["timestamp"] == source["timestamp"]
        assert item["metadata"]["world_id"] == source["world_id"]
        assert f"episode:{source['episode_id']}" in item["tags"]
        if source["event_type"] == "action":
            initial = next(
                event for event in world.agent_events
                if event["episode_id"] == source["episode_id"]
                and event["event_type"] == "initial_observation"
            )
            environment = initial["payload"]["environment"]
            assert item["metadata"]["environment"] == environment
            assert f"environment:{environment}" in item["tags"]


def test_simulation_is_explicitly_ineligible_and_never_promoted():
    world = _world(simulation_every=1)
    items = build_retain_items(world.agent_events)
    simulation = next(
        item for item in items
        if item["metadata"]["source_type"] == "simulation"
    )
    assert "source:simulation" in simulation["tags"]
    assert simulation["metadata"]["payload_evidence_eligible"] == "False"
    assert "M1" not in simulation["content"]


def test_causal_candidates_require_verified_three_event_chain():
    world = _world(simulation_every=0)
    candidates = causal_effect_evidence_candidates(world.agent_events)
    assert candidates
    arm_counts = {
        target: sum(candidate["target_x"] == target for candidate in candidates)
        for target in (-1.0, 1.0)
    }
    assert arm_counts[-1.0] >= 5
    assert arm_counts[1.0] >= 5
    for candidate in candidates:
        assert candidate["evidence_status"] == "candidate_only"
        assert candidate["action_event_id"]
        assert candidate["post_action_event_id"]
        assert candidate["delayed_outcome_event_id"]


def test_recall_modes_keep_raw_fact_and_shared_observation_paths_distinct():
    from awia.hindsight_adapter import build_recall_options

    raw = build_recall_options(
        ["episode:ep-1", "source:real_action"],
        include_observations=False,
    )
    full = build_recall_options(
        ["episode:ep-1", "source:real_action"],
        include_observations=True,
    )
    assert raw["tags_match"] == "all_strict"
    assert raw["types"] == ["world", "experience"]
    assert full["tags_match"] == "all"
    assert full["types"] == ["world", "experience", "observation"]
    assert raw["include_source_facts"] is True
    assert full["include_source_facts"] is True


def test_recall_options_reject_empty_or_malformed_tags():
    from awia.hindsight_adapter import build_recall_options

    for tags in ([], ["episode:ep-1", None], [""], "episode:ep-1"):
        try:
            build_recall_options(tags, include_observations=False)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected invalid tags to fail closed: {tags!r}")


def test_empirical_ids_exclude_simulation_events():
    world = _world(simulation_every=1)
    ids = set(empirical_evidence_event_ids(world.agent_events))
    simulations = {
        event["event_id"]
        for event in world.agent_events
        if event["source_type"] == "simulation"
    }
    assert ids.isdisjoint(simulations)


def test_streaming_retain_preserves_chronological_event_order():
    world = _world(simulation_every=10)
    expected_ids = [event["event_id"] for event in world.agent_events]

    class FakeClient:
        def __init__(self):
            self.batches = []

        async def aretain_batch(self, *, bank_id, items):
            self.batches.append(items)
            return {"item_count": len(items)}

    client = FakeClient()
    results = asyncio.run(
        retain_events_streaming(
            client,
            bank_id=bank_id_for_world(world.agent_events[0]["world_id"]),
            events=world.agent_events,
            events_per_batch=50,
        )
    )
    assert len(results) == (len(expected_ids) + 49) // 50
    retained_ids = [
        item["document_id"]
        for batch in client.batches
        for item in batch
    ]
    assert retained_ids == expected_ids


def test_recall_wrapper_passes_explicit_full_recall_options():
    class FakeClient:
        def __init__(self):
            self.call = None

        async def arecall(self, **kwargs):
            self.call = kwargs
            return {"results": []}

    client = FakeClient()
    result = asyncio.run(
        recall_memories(
            client,
            bank_id="awia-bm-world-1",
            query="retrieve the episode history",
            tags=["episode:ep-1"],
            include_observations=True,
            max_tokens=1234,
        )
    )
    assert result == {"results": []}
    assert client.call["tags_match"] == "all"
    assert client.call["types"] == ["world", "experience", "observation"]
    assert client.call["include_source_facts"] is True
    assert client.call["include_chunks"] is True
    assert client.call["max_tokens"] == 1234


def test_observation_source_validation_fails_closed():
    facts = [
        {
            "id": "fact-1",
            "metadata": {
                "source_type": "real_action",
                "episode_id": "episode-1",
                "environment": "environment-A",
            },
        },
        {
            "id": "fact-2",
            "metadata": {
                "source_type": "real_observation",
                "episode_id": "episode-1",
                "environment": "environment-A",
            },
        },
    ]
    observation = {"source_fact_ids": ["fact-1", "fact-2"]}
    assert validate_observation_sources(
        observation, facts,
        source_facts_truncated=False,
        expected_episode_id="episode-1",
        expected_environment="environment-A",
    )
    assert not validate_observation_sources(
        observation, facts,
        source_facts_truncated=False,
        expected_episode_id="episode-2",
    )
    assert not validate_observation_sources(
        observation, facts, source_facts_truncated=True
    )
    assert not validate_observation_sources(
        {"source_fact_ids": ["missing"]}, facts,
        source_facts_truncated=False,
    )
    assert not validate_observation_sources(
        {"source_fact_ids": ["fact-1", "fact-1"]}, facts,
        source_facts_truncated=False,
    )
    simulation_facts = [
        {**facts[0], "metadata": {**facts[0]["metadata"], "source_type": "simulation"}},
        facts[1],
    ]
    assert not validate_observation_sources(
        observation, simulation_facts, source_facts_truncated=False
    )


def test_observation_provenance_accepts_sdk_model_objects():
    from types import SimpleNamespace

    observation = SimpleNamespace(source_fact_ids=["fact-1"])
    source_facts = {
        "fact-1": SimpleNamespace(
            id="fact-1",
            metadata={
                "source_type": "real_observation",
                "episode_id": "episode-1",
                "environment": "environment-A",
            },
        )
    }
    assert validate_observation_sources(
        observation,
        source_facts,
        source_facts_truncated=False,
        expected_episode_id="episode-1",
        expected_environment="environment-A",
    )


def test_ensure_world_bank_uses_world_scoped_bank_and_observations():
    class FakeClient:
        def __init__(self):
            self.kwargs = None

        async def acreate_bank(self, **kwargs):
            self.kwargs = kwargs
            return {"created": True}

    world = _world()
    client = FakeClient()
    result = asyncio.run(
        ensure_world_bank(client, world.agent_events[0]["world_id"])
    )
    assert result["created"] is True
    assert client.kwargs["bank_id"] == bank_id_for_world(world.agent_events[0]["world_id"])
    assert client.kwargs["enable_observations"] is True


def test_exact_episode_retrieval_round_trips_original_documents():
    from types import SimpleNamespace

    world = _world()
    episode_id = world.agent_events[0]["episode_id"]
    events = [event for event in world.agent_events if event["episode_id"] == episode_id]
    documents = {
        event["event_id"]: json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        for event in events
    }

    class FakeDocuments:
        async def list_documents(self, **kwargs):
            assert kwargs["tags"] == [f"episode:{episode_id}"]
            assert kwargs["tags_match"] == "all_strict"
            return SimpleNamespace(
                items=[SimpleNamespace(id=document_id) for document_id in documents],
                next_cursor=None,
            )

        async def get_document(self, *, bank_id, document_id):
            return SimpleNamespace(original_text=documents[document_id])

    class FakeClient:
        documents = FakeDocuments()

    restored = asyncio.run(
        fetch_exact_episode_events(
            FakeClient(),
            bank_id=bank_id_for_world(events[0]["world_id"]),
            episode_id=episode_id,
        )
    )
    assert restored == sorted(events, key=lambda event: (event["timestamp"], event["event_id"]))


def test_exact_episode_retrieval_fails_closed_when_original_text_is_missing():
    from types import SimpleNamespace

    world = _world()
    episode_id = world.agent_events[0]["episode_id"]
    events = [event for event in world.agent_events if event["episode_id"] == episode_id]

    class FakeDocuments:
        async def list_documents(self, **kwargs):
            return SimpleNamespace(
                items=[SimpleNamespace(id=events[0]["event_id"])],
                next_cursor=None,
            )

        async def get_document(self, *, bank_id, document_id):
            return SimpleNamespace(original_text=None)

    class FakeClient:
        documents = FakeDocuments()

    try:
        asyncio.run(
            fetch_exact_episode_events(
                FakeClient(),
                bank_id=bank_id_for_world(events[0]["world_id"]),
                episode_id=episode_id,
            )
        )
    except ValueError as exc:
        assert "original_text is unavailable" in str(exc)
    else:
        raise AssertionError("missing original_text must fail closed")


def test_retain_events_calls_hindsight_batch_api_without_sdk_import():
    world = _world(simulation_every=0)

    class FakeClient:
        def __init__(self):
            self.call = None

        async def aretain_batch(self, *, bank_id, items):
            self.call = {"bank_id": bank_id, "items": items}
            return {"success": True, "item_count": len(items)}

    client = FakeClient()
    result = asyncio.run(
        retain_events(
            client,
            bank_id=bank_id_for_world(world.agent_events[0]["world_id"]),
            events=world.agent_events,
        )
    )
    assert result["success"] is True
    assert client.call["bank_id"] == bank_id_for_world(world.agent_events[0]["world_id"])
    assert client.call["items"] == build_retain_items(world.agent_events)


def test_causal_candidate_rejects_initial_observation_after_intervention():
    world = _world(simulation_every=0)
    candidates = causal_effect_evidence_candidates(world.agent_events)
    assert candidates
    target_episode = candidates[0]["episode_id"]
    events = json.loads(json.dumps(world.agent_events))
    initial = next(
        event for event in events
        if event["episode_id"] == target_episode
        and event["event_type"] == "initial_observation"
    )
    post = next(
        event for event in events
        if event["episode_id"] == target_episode
        and event["event_type"] == "post_action_observation"
    )
    initial["timestamp"] = post["timestamp"]
    events.sort(key=lambda event: (event["timestamp"], event["event_id"]))

    revised = causal_effect_evidence_candidates(events)
    assert target_episode not in {row["episode_id"] for row in revised}


def test_bank_namespace_isolates_repeated_world_runs():
    import uuid

    world_id = _world().agent_events[0]["world_id"]
    first_namespace = str(uuid.uuid4())
    second_namespace = str(uuid.uuid4())
    first = bank_id_for_world(world_id, first_namespace)
    second = bank_id_for_world(world_id, second_namespace)
    assert first != second
    assert first.startswith(f"awia-bm-{world_id}-")
    assert bank_id_for_world(world_id) == f"awia-bm-{world_id}"
