# Phase VI: Architecture & Production Design Document

## 1. Scale Strategy (500,000+ Records)

**How would you collect 500,000 startups, products, and research papers without manual intervention?**

To scale to half a million records, the single-process asyncio architecture used in the demo must transition to a horizontally scalable, distributed system.

*   **Distributed Task Queue:** Migrate from in-memory `asyncio.gather` to a distributed queue like Celery or BullMQ, backed by Redis or RabbitMQ.
*   **Horizontal Scaling:** Deploy multiple scraper worker nodes across container orchestration platforms (like Kubernetes or AWS ECS). Each worker pulls from the central queue, enabling infinite scaling.
*   **Batch Processing:** Process target URLs in batches (e.g., 500-1000 at a time) to prevent memory bloat on individual nodes and allow for checkpointing.
*   **Incremental Checkpointing:** Save progress frequently. If a node fails, it only drops its current batch, which is automatically re-queued.
*   **Decoupled Architecture:** Separate the *Crawling* (fetching HTML) from the *Parsing/Extraction* (LLM/Regex processing). Crawlers push raw HTML to an S3/GCS bucket, and Extraction workers process them asynchronously.

## 2. Handling 413s & 429s

**Your exact strategy for managing context windows and rate limits across thousands of concurrent extractions.**

*   **Handling 413 Payload Too Large (Context Limits):**
    *   *Intelligent Chunking:* Use the implemented `chunking.py` module. Strip all non-semantic HTML (scripts, nav, footers, styles) before sending.
    *   *Semantic Splitting:* If text exceeds `max_tokens - 1000` (buffer for the prompt/response), split it at paragraph or sentence boundaries (`\n\n` or `. `), never mid-word.
    *   *Dynamic Truncation:* For extremely long pages where we only need high-level data (e.g., a startup's description), truncate the payload at a safe character limit (e.g., 100,000 chars) preserving the beginning where the most critical information usually resides.

*   **Handling 429 Too Many Requests (Rate Limits):**
    *   *Token Bucket & Jitter:* Implement strict client-side rate limiters per provider (e.g., 15 RPM for Gemini). Introduce random jitter (0-20%) to prevent thundering herd problems when retrying.
    *   *Exponential Backoff:* When a 429 is hit, wait `(2^retry_count) * base_delay + jitter`.
    *   *Multi-Tier Fallback Chain (Provider Rotation):* This is the core defense. If Gemini hits a 429, the orchestrator immediately shifts the payload to Groq Llama 3. This effectively multiplies our total throughput capacity without paying for higher tiers.

## 3. Freshness Tracking

**How your architecture ensures we never process the same article/job twice across distributed crawler nodes.**

To guarantee extreme freshness (24 hours) and prevent duplicate processing across distributed nodes:

*   **URL & Content Hashing:** Before processing an article, generate a cryptographic hash (SHA-256) of the URL and/or the core content body.
*   **Distributed Deduplication (Redis Set/Bloom Filter):** Store these hashes in a centralized, high-performance datastore.
    *   For millions of records, use a **Redis Bloom Filter** (O(1) time complexity, minimal memory footprint) to quickly check "Has this been processed?".
    *   For exact uniqueness, use a Redis `SET` with a TTL (Time To Live). Set the TTL to 48 hours. If the URL exists, skip it. If not, add it and process.
*   **Timestamp Normalization Engine:** Use a robust parser (like the implemented `_normalize_date`) that can handle relative ("2 hours ago") and fuzzy dates, immediately dropping anything older than the `FRESHNESS_CUTOFF`.

## 4. Storage Strategy

**Justify your choice of primary database and vector/graph storage for mapping complex relationships.**

*   **Primary Database: PostgreSQL (Relational/JSONB)**
    *   *Why:* We need strict schema enforcement (ACID compliance) for the canonical records (`StartupEntity`, `JobEntity`), but flexibility for the unstructured data returned by LLMs. PostgreSQL's `JSONB` column type offers the perfect hybrid: strict relational ties between entities with fast, indexable JSON storage for the variable metadata.
*   **Vector Storage: Qdrant (Open Source)**
    *   *Why:* Used for advanced Entity Resolution and semantic search. When fuzzy matching (RapidFuzz) fails on "AI Company Inc" vs "AI_Co", embedding the descriptions into a vector space allows us to determine if they are mathematically the same entity. Qdrant is fast, free to self-host, and highly scalable.
*   **Graph Storage: Neo4j (Community Edition)**
    *   *Why:* The AI ecosystem is fundamentally a graph. Startups *create* Products, *publish* Research Papers, and *post* Jobs. Neo4j allows us to natively query complex relationships (e.g., "Find all Startups founded in 2023 that published a Paper with >1000 GitHub stars and are currently hiring Remote Engineers"). Relational DBs struggle with these multi-hop JOINs at scale; graph databases excel at them.
