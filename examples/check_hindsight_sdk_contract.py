"""Verify the pinned Hindsight v1.3.2 Python SDK surface without a live server."""
from __future__ import annotations

import inspect
from importlib.metadata import version

from hindsight_client import Hindsight
from hindsight_client_api.models.memory_item import MemoryItem


def main() -> None:
    installed = version("hindsight-client")
    if installed != "1.3.2":
        raise SystemExit(f"expected hindsight-client 1.3.2, found {installed}")

    item_fields = set(MemoryItem.model_fields)
    required_item_fields = {
        "content", "timestamp", "context", "document_id",
        "metadata", "tags", "observation_scopes",
    }
    if not required_item_fields.issubset(item_fields):
        raise SystemExit(f"unexpected MemoryItem schema: {sorted(item_fields)}")

    client = Hindsight(base_url="http://127.0.0.1:8888")
    required_async = ("acreate_bank", "aretain_batch", "arecall")
    for name in required_async:
        method = getattr(client, name, None)
        if method is None or not inspect.iscoroutinefunction(method):
            raise SystemExit(f"missing async SDK method: {name}")

    retain_params = set(inspect.signature(client.aretain_batch).parameters)
    bank_params = set(inspect.signature(client.acreate_bank).parameters)
    if "bank_id" not in bank_params:
        raise SystemExit(f"unexpected acreate_bank signature: {sorted(bank_params)}")

    if not {"bank_id", "items"}.issubset(retain_params):
        raise SystemExit(f"unexpected aretain_batch signature: {sorted(retain_params)}")

    recall_params = set(inspect.signature(client.arecall).parameters)
    required_recall = {
        "bank_id", "query", "max_tokens", "types", "tags", "tags_match",
        "include_chunks", "include_source_facts",
    }
    if not required_recall.issubset(recall_params):
        raise SystemExit(f"unexpected arecall signature: {sorted(recall_params)}")

    documents = getattr(client, "documents", None)
    if documents is None:
        raise SystemExit("missing client.documents API")
    for name in ("list_documents", "get_document"):
        method = getattr(documents, name, None)
        if method is None or not inspect.iscoroutinefunction(method):
            raise SystemExit(f"missing async Documents API method: {name}")

    list_params = set(inspect.signature(documents.list_documents).parameters)
    get_params = set(inspect.signature(documents.get_document).parameters)
    if not {"bank_id", "tags", "tags_match", "limit", "cursor"}.issubset(list_params):
        raise SystemExit(f"unexpected list_documents signature: {sorted(list_params)}")
    if not {"bank_id", "document_id"}.issubset(get_params):
        raise SystemExit(f"unexpected get_document signature: {sorted(get_params)}")

    print("Hindsight SDK contract: PASS")
    print(f"hindsight-client={installed}")
    print("async methods: acreate_bank, aretain_batch, arecall")
    print("documents methods: list_documents, get_document")
    print("MemoryItem field contract: PASS")
    print("required async method parameters: PASS")
    print("No HTTP request or live service was used.")


if __name__ == "__main__":
    main()
