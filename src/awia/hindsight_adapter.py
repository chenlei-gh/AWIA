"""Pure, fail-closed Hindsight v1.3.2 adapter primitives for AWIA-BM.

This module deliberately avoids importing the optional Hindsight SDK. It maps
only validated agent-visible events and never reads evaluator-only files.
"""
from __future__ import annotations

import json
import uuid
from collections import defaultdict
from typing import Any, Mapping, Sequence

from .biomemory_synthetic import validate_agent_visible


def bank_id_for_world(world_id: str, bank_namespace: str | None = None) -> str:
    """Return a world-scoped bank ID, optionally isolated to one experiment run."""
    if not isinstance(world_id, str) or not world_id:
        raise ValueError("world_id must be a non-empty string")
    if bank_namespace is None:
        return f"awia-bm-{world_id}"
    try:
        namespace = uuid.UUID(bank_namespace)
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError("bank_namespace must be a UUID") from exc
    return f"awia-bm-{world_id}-{namespace.hex}"


def _metadata_for_event(
    event: Mapping[str, Any], episode_environment: str | None = None
) -> dict[str, str]:
    payload = event["payload"]
    metadata = {
        "event_id": str(event["event_id"]),
        "world_id": str(event["world_id"]),
        "episode_id": str(event["episode_id"]),
        "event_type": str(event["event_type"]),
        "source_type": str(event["source_type"]),
    }
    environment = payload.get("environment", episode_environment)
    if environment is not None:
        metadata["environment"] = str(environment)

    # Preserve only agent-visible scalar payload fields as searchable metadata.
    # The complete, typed payload remains losslessly serialized in content.
    for key in (
        "action_type",
        "control_assignment",
        "execution_status",
        "target_x",
        "evidence_eligible",
    ):
        value = payload.get(key)
        if value is not None:
            metadata[f"payload_{key}"] = str(value)
    if any(not isinstance(value, str) for value in metadata.values()):
        raise ValueError("Hindsight metadata values must all be strings")
    return metadata


def _tags_for_event(
    event: Mapping[str, Any], episode_environment: str | None = None
) -> list[str]:
    payload = event["payload"]
    tags = [
        f"episode:{event['episode_id']}",
        f"event:{event['event_type']}",
        f"source:{event['source_type']}",
    ]
    environment = payload.get("environment", episode_environment)
    if environment is not None:
        tags.append(f"environment:{environment}")

    if event["event_type"] == "action":
        tags.append(f"intervention:{payload['action_type']}")
        if payload["control_assignment"]:
            tags.append("assignment:assigned")
        tags.append(f"execution:{payload['execution_status']}")
        target = payload.get("target_x")
        if target is not None:
            tags.append(f"target:{target}")
    return sorted(set(tags))


def _event_to_retain_item(
    event: Mapping[str, Any], episode_environment: str | None = None
) -> dict[str, Any]:
    content = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {
        "content": content,
        "timestamp": event["timestamp"],
        "context": (
            "AWIA-BM source event; "
            f"event_type={event['event_type']}; source_type={event['source_type']}"
        ),
        "document_id": event["event_id"],
        "metadata": _metadata_for_event(event, episode_environment),
        "tags": _tags_for_event(event, episode_environment),
        "observation_scopes": "shared",
    }


def build_retain_items(events: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate a complete one-world event stream and map one event per document."""
    if not events:
        raise ValueError("events must be non-empty")
    validate_agent_visible(events)
    world_ids = {event["world_id"] for event in events}
    if len(world_ids) != 1:
        raise ValueError("one Hindsight bank must contain exactly one world")
    episode_environments = {
        event["episode_id"]: event["payload"]["environment"]
        for event in events
        if event["event_type"] == "initial_observation"
    }
    if len(episode_environments) == 0:
        raise ValueError("each episode must have an initial observation")
    items = [
        _event_to_retain_item(event, episode_environments.get(event["episode_id"]))
        for event in events
    ]
    document_ids = [item["document_id"] for item in items]
    if len(document_ids) != len(set(document_ids)):
        raise ValueError("document_id values must be unique")
    return items


async def ensure_world_bank(
    client: Any,
    world_id: str,
    *,
    bank_namespace: str | None = None,
) -> Any:
    """Create/update a world bank isolated to an optional experiment namespace."""
    return await client.acreate_bank(
        bank_id=bank_id_for_world(world_id, bank_namespace),
        enable_observations=True,
    )


async def retain_events(
    client: Any,
    *,
    bank_id: str,
    events: Sequence[dict[str, Any]],
    bank_namespace: str | None = None,
) -> Any:
    """Call the Hindsight async batch API with validated per-event documents."""
    if not isinstance(bank_id, str) or not bank_id.startswith("awia-bm-"):
        raise ValueError("bank_id must be an AWIA-BM world-scoped bank ID")
    items = build_retain_items(events)
    expected_bank = bank_id_for_world(events[0]["world_id"], bank_namespace)
    if bank_id != expected_bank:
        raise ValueError("bank_id does not match the events' world_id")
    return await client.aretain_batch(bank_id=bank_id, items=items)


def build_recall_options(
    tags: Sequence[str],
    *,
    include_observations: bool,
) -> dict[str, Any]:
    """Build the two audited recall modes without silently dropping shared observations."""
    if isinstance(tags, (str, bytes)):
        raise ValueError("tags must be a sequence of tag strings, not a single string")
    raw_tags = list(tags)
    if not raw_tags or any(not isinstance(tag, str) or not tag for tag in raw_tags):
        raise ValueError("recall requires a non-empty list of non-empty tags")
    normalized_tags = sorted(set(raw_tags))
    options: dict[str, Any] = {
        "tags": normalized_tags,
        "tags_match": "all" if include_observations else "all_strict",
        "include_chunks": True,
        "include_source_facts": True,
        "types": (
            ["world", "experience", "observation"]
            if include_observations
            else ["world", "experience"]
        ),
    }
    return options


async def retain_events_streaming(
    client: Any,
    *,
    bank_id: str,
    events: Sequence[dict[str, Any]],
    events_per_batch: int = 100,
    bank_namespace: str | None = None,
) -> list[Any]:
    """Retain an event stream in chronological batches for P9 stability tests."""
    if isinstance(events_per_batch, bool) or not isinstance(events_per_batch, int) or events_per_batch < 1:
        raise ValueError("events_per_batch must be a positive integer")
    if not isinstance(bank_id, str) or not bank_id.startswith("awia-bm-"):
        raise ValueError("bank_id must be an AWIA-BM world-scoped bank ID")
    items = build_retain_items(events)
    if bank_id != bank_id_for_world(events[0]["world_id"], bank_namespace):
        raise ValueError("bank_id does not match the events' world_id and namespace")

    results = []
    for start_index in range(0, len(items), events_per_batch):
        batch_items = items[start_index : start_index + events_per_batch]
        results.append(
            await client.aretain_batch(bank_id=bank_id, items=batch_items)
        )
    return results


async def recall_memories(
    client: Any,
    *,
    bank_id: str,
    query: str,
    tags: Sequence[str],
    include_observations: bool,
    max_tokens: int = 2000,
) -> Any:
    """Call Hindsight recall with an explicit, audited retrieval mode."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if not isinstance(bank_id, str) or not bank_id.startswith("awia-bm-"):
        raise ValueError("bank_id must be an AWIA-BM world-scoped bank ID")
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens < 1:
        raise ValueError("max_tokens must be a positive integer")
    options = build_recall_options(tags, include_observations=include_observations)
    return await client.arecall(
        bank_id=bank_id,
        query=query,
        max_tokens=max_tokens,
        **options,
    )


async def fetch_exact_episode_events(
    client: Any,
    *,
    bank_id: str,
    episode_id: str,
    page_size: int = 100,
    bank_namespace: str | None = None,
) -> list[dict[str, Any]]:
    """Rebuild one episode from exact original documents; fail closed on null text."""
    if not isinstance(episode_id, str) or not episode_id:
        raise ValueError("episode_id must be a non-empty string")
    if isinstance(page_size, bool) or not isinstance(page_size, int) or page_size < 1:
        raise ValueError("page_size must be a positive integer")

    document_ids: list[str] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()
    while True:
        if cursor is not None:
            if cursor in seen_cursors:
                raise ValueError("Hindsight document pagination cursor repeated")
            seen_cursors.add(cursor)
        response = await client.documents.list_documents(
            bank_id=bank_id,
            tags=[f"episode:{episode_id}"],
            tags_match="all_strict",
            limit=page_size,
            cursor=cursor,
        )
        items = response.get("items", []) if isinstance(response, Mapping) else getattr(response, "items", None)
        if not isinstance(items, list):
            raise ValueError("Hindsight document listing returned an invalid items collection")
        for item in items:
            document_id = item.get("id") if isinstance(item, Mapping) else getattr(item, "id", None)
            if not isinstance(document_id, str) or not document_id:
                raise ValueError("Hindsight document listing returned an invalid document ID")
            document_ids.append(document_id)
        cursor = (
            response.get("next_cursor")
            if isinstance(response, Mapping)
            else getattr(response, "next_cursor", None)
        )
        if not cursor:
            break

    if not document_ids or len(document_ids) != len(set(document_ids)):
        raise ValueError("episode document listing is empty or contains duplicate IDs")

    events = []
    for document_id in document_ids:
        document = await client.documents.get_document(
            bank_id=bank_id,
            document_id=document_id,
        )
        original_text = (
            document.get("original_text")
            if isinstance(document, Mapping)
            else getattr(document, "original_text", None)
        )
        if not isinstance(original_text, str):
            raise ValueError("Hindsight original_text is unavailable; exact retrieval is unsupported")
        try:
            event = json.loads(original_text)
        except json.JSONDecodeError as exc:
            raise ValueError("Hindsight original_text is not a valid AWIA event JSON record") from exc
        if not isinstance(event, dict) or event.get("event_id") != document_id:
            raise ValueError("Hindsight document ID does not match the original event ID")
        if event.get("episode_id") != episode_id:
            raise ValueError("Hindsight returned a document from another episode")
        events.append(event)

    events.sort(key=lambda event: (event["timestamp"], event["event_id"]))
    validate_agent_visible(events)
    if bank_id != bank_id_for_world(events[0]["world_id"], bank_namespace):
        raise ValueError("exact episode documents came from the wrong world/run bank")
    return events


def empirical_evidence_event_ids(
    events: Sequence[dict[str, Any]],
) -> list[str]:
    """Return IDs of agent-visible real event records, never simulation records."""
    if not events:
        raise ValueError("events must be non-empty")
    validate_agent_visible(events)
    return [
        event["event_id"]
        for event in events
        if event["source_type"] in {"real_observation", "real_action"}
    ]


def causal_effect_evidence_candidates(
    events: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build candidate episode chains; this does not identify a causal effect."""
    if not events:
        raise ValueError("events must be non-empty")
    validate_agent_visible(events)
    grouped: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for event in events:
        grouped[event["episode_id"]][event["event_type"]] = event

    candidates = []
    for episode_id, rows in grouped.items():
        initial = rows.get("initial_observation")
        action = rows.get("action")
        post = rows.get("post_action_observation")
        outcome = rows.get("delayed_outcome")
        if not initial or not action or not post or not outcome:
            continue
        payload = action["payload"]
        if (
            payload.get("action_type") != "randomized_do_x"
            or payload.get("control_assignment") is not True
            or payload.get("execution_status") != "executed"
            or action["source_type"] != "real_action"
            or post["source_type"] != "real_observation"
            or outcome["source_type"] != "real_observation"
        ):
            continue
        if not (
            initial["world_id"] == action["world_id"] == post["world_id"] == outcome["world_id"]
            and initial["episode_id"] == action["episode_id"] == post["episode_id"] == outcome["episode_id"]
            and initial["timestamp"] <= action["timestamp"] <= post["timestamp"] <= outcome["timestamp"]
        ):
            continue
        environment = initial["payload"].get("environment")
        if (
            not isinstance(environment, str)
            or post["payload"].get("environment") != environment
            or outcome["payload"].get("environment") != environment
        ):
            continue
        candidates.append(
            {
                "episode_id": episode_id,
                "action_event_id": action["event_id"],
                "post_action_event_id": post["event_id"],
                "delayed_outcome_event_id": outcome["event_id"],
                "environment": environment,
                "target_x": payload.get("target_x"),
                "evidence_status": "candidate_only",
            }
        )
    return sorted(candidates, key=lambda row: row["episode_id"])


def validate_observation_sources(
    observation: Any,
    source_facts: Sequence[Any] | Mapping[str, Any],
    *,
    source_facts_truncated: bool | None,
    expected_episode_id: str | None = None,
    expected_environment: str | None = None,
) -> bool:
    """Fail closed unless every observation source is present and eligible."""
    if source_facts_truncated is not False:
        return False
    if (
        not isinstance(source_facts, (Mapping, Sequence))
        or isinstance(source_facts, (str, bytes))
    ):
        return False
    source_ids = (
        observation.get("source_fact_ids")
        if isinstance(observation, Mapping)
        else getattr(observation, "source_fact_ids", None)
    )
    if (
        not isinstance(source_ids, list)
        or not source_ids
        or any(not isinstance(source_id, str) or not source_id for source_id in source_ids)
        or len(source_ids) != len(set(source_ids))
    ):
        return False

    facts = source_facts.values() if isinstance(source_facts, Mapping) else source_facts
    by_id: dict[str, Any] = {}
    for fact in facts:
        fact_id = fact.get("id") if isinstance(fact, Mapping) else getattr(fact, "id", None)
        if isinstance(fact_id, str):
            if fact_id in by_id:
                return False
            by_id[fact_id] = fact
    if any(source_id not in by_id for source_id in source_ids):
        return False

    for source_id in source_ids:
        fact = by_id[source_id]
        metadata = fact.get("metadata") if isinstance(fact, Mapping) else getattr(fact, "metadata", None)
        if not isinstance(metadata, Mapping):
            return False
        if metadata.get("source_type") not in {"real_observation", "real_action"}:
            return False
        if expected_episode_id is not None and metadata.get("episode_id") != expected_episode_id:
            return False
        if (
            expected_environment is not None
            and metadata.get("environment") != expected_environment
        ):
            return False
    return True
