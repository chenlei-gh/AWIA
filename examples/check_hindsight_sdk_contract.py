"""Verify the pinned Hindsight v1.3.2 Python SDK surface without a live server."""
from __future__ import annotations

import inspect
from importlib.metadata import version

from hindsight_client import Hindsight


def main() -> None:
    installed = version("hindsight-client")
    if installed != "1.3.2":
        raise SystemExit(f"expected hindsight-client 1.3.2, found {installed}")

    client = Hindsight(base_url="http://127.0.0.1:8888")
    required_async = ("aretain_batch", "arecall")
    for name in required_async:
        method = getattr(client, name, None)
        if method is None or not inspect.iscoroutinefunction(method):
            raise SystemExit(f"missing async SDK method: {name}")

    retain_params = set(inspect.signature(client.aretain_batch).parameters)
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

    print("Hindsight SDK contract: PASS")
    print(f"hindsight-client={installed}")
    print("async methods: aretain_batch, arecall")
    print("documents methods: list_documents, get_document")
    print("required async method parameters: PASS")
    print("No HTTP request or live service was used.")


if __name__ == "__main__":
    main()
