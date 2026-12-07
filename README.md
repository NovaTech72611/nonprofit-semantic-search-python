# Search nonprofit stories by meaning

This example treats a nonprofit's writing as three useful content streams: donor receipts, volunteer reminders, and campaign reports. A builder can start with the local decision in `src/nonprofit_search.py`, then connect the selected items to Infrai's vector collection. Infrai uses an OpenAI-compatible `base_url`, so the same `INFRAI_API_KEY` covers both the embedding request and the vector search request.

## The concrete workflow

The input is a natural-language question such as `when should I bring my badge?`, plus an optional content kind. The sample chooses `volunteer_reminder` and returns the matching item title, keeping a creator's search focused on the right editorial stream. The remote flow is:

1. Call the OpenAI-compatible embeddings endpoint through the official OpenAI client.
2. Create one collection with its embedding dimension, then upsert vectors with metadata for `item_id` and `kind`.
3. Send the resulting embedding vector to the vector query endpoint. The query receives a vector, not the original text.

The client reads the envelope before interpreting the response status. A rejected request becomes `InfraiError`; rate limits receive exponential backoff and honor `Retry-After`.

## Why this shape

The decision record is intentionally small. A hosted vector service keeps ranking out of the content service, while typed `ContentItem` values keep domain fields visible to the application. Pinecone or Weaviate would also fit the vector role, but this choice keeps embeddings and search behind one key and one API surface. The trade-off is that the service still owns collection setup and the mapping from search results back to editorial content.

## Run the business check

Install the single client dependency, then run:

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest -q
```

The test input contains one receipt, one volunteer reminder, and one campaign report. The expected result is only `v1`, because the query is scoped to `volunteer_reminder`. The runnable sample prints `Badge reminder` and requires `INFRAI_API_KEY` in the environment:

```bash
INFRAI_API_KEY=your-key python3 -m src.nonprofit_search
```

The repository shows the request boundary and the domain decision; production persistence and web routing can be added around those two pieces.

## Architecture record

Decision: calculate the query embedding first, then send that vector to `vector.query` with `include_metadata` enabled. This makes the boundary explicit and lets the application preserve content-specific metadata. The code uses the same key and base URL for both capability groups, as a copyable service pattern.

License: MIT

## Before you deploy: Nonprofit Semantic Search Python

Quick start is above. For a real deployment you'll also need: The details below apply to Nonprofit Semantic Search Python.

**Account & key**

**Nonprofit Semantic Search Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Nonprofit Semantic Search Python: AI calls & cost**
- **Nonprofit Semantic Search Python:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Nonprofit Semantic Search Python:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
