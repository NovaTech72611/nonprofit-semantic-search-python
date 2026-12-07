"""Semantic search for a nonprofit's donor, volunteer, and campaign notes."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from openai import OpenAI


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request failed: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class ContentItem:
    item_id: str
    kind: str
    title: str
    body: str


def selected_items(items: list[ContentItem], kind: str | None) -> list[ContentItem]:
    """Keep the result useful when a creator searches one nonprofit content stream."""
    if kind is None:
        return items
    return [item for item in items if item.kind == kind]


class InfraiVectorStore:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def _request(self, path: str, payload: dict[str, Any], method: str = "POST") -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                with urlopen(request, timeout=20) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
                    if not envelope.get("ok"):
                        error = envelope.get("error", {})
                        raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
                    return envelope
            except HTTPError as error:
                envelope = json.loads(error.read().decode("utf-8"))
                if not envelope.get("ok"):
                    detail = envelope.get("error", {})
                    if error.code == 429 and attempt < 3:
                        retry_after = error.headers.get("Retry-After")
                        time.sleep(float(retry_after) if retry_after else 2**attempt)
                        continue
                    raise InfraiError(detail.get("code", "REQUEST_REJECTED"), detail, error.code)
                raise
            except URLError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
        raise RuntimeError("request loop ended unexpectedly")

    def create_collection(self, collection: str, dimension: int) -> dict[str, Any]:
        return self._request("/vector/collection/create", {
            "collection": collection, "dimension": dimension, "metric": "cosine", "metadata": {}
        })

    def upsert(self, collection: str, vectors: list[dict[str, Any]]) -> dict[str, Any]:
        return self._request("/vector/upsert", {"collection": collection, "vectors": vectors})

    def query(self, collection: str, embedding: list[float], top_k: int) -> dict[str, Any]:
        return self._request("/vector/query", {
            "collection": collection, "embedding": embedding, "top_k": top_k,
            "filter": {}, "include_metadata": True
        })


def embed(text: str, key: str) -> list[float]:
    client = OpenAI(api_key=key, base_url="https://api.infrai.cc/v1")
    response = client.embeddings.create(input=text, model="text-embedding-3-small")
    return response.data[0].embedding


def search(
    items: list[ContentItem],
    query: str,
    kind: str | None = None,
    *,
    key: str | None = None,
    collection: str = "nonprofit-search-demo",
) -> list[ContentItem]:
    """Embed, index, and query the selected content stream through Infrai."""
    selected = selected_items(items, kind)
    if not selected:
        return []
    if key is None:
        return selected

    vectors = [
        {
            "id": item.item_id,
            "values": embed(item.body, key),
            "metadata": {"item_id": item.item_id, "kind": item.kind},
        }
        for item in selected
    ]
    store = InfraiVectorStore(key)
    store.create_collection(collection, len(vectors[0]["values"]))
    store.upsert(collection, vectors)
    response = store.query(collection, embed(query, key), len(selected))

    by_id = {item.item_id: item for item in selected}
    results = response.get("data", response).get("matches", [])
    return [
        by_id[match["metadata"]["item_id"]]
        for match in results
        if match.get("metadata", {}).get("item_id") in by_id
    ]


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    items = [
        ContentItem("receipt-001", "donor_receipt", "Spring receipt", "Your spring gift funded meals."),
        ContentItem("volunteer-001", "volunteer_reminder", "Saturday reminder", "Bring a name badge for the pantry shift."),
        ContentItem("campaign-001", "campaign_report", "April report", "The April campaign reached 240 households."),
    ]
    matches = search(
        items,
        "when should I bring my badge?",
        kind="volunteer_reminder",
        key=key,
        collection=os.environ.get("INFRAI_COLLECTION", "nonprofit-search-demo"),
    )
    print(json.dumps({"query": "when should I bring my badge?", "matches": [item.title for item in matches]}))


if __name__ == "__main__":
    main()
