# 📣 Maintainer Response — “Proposed Architectural Changes for 100M+ Monthly URLs & Multi‑Cloud Deployment”

Thanks for the thoughtful proposal and for pushing toward the 100M+ URLs/month target. Below is a point‑by‑point review with decisions and safer alternatives.

---

## 1) 🚫 Local `set` Filter in `middlewares.py`
**Concerns:**
- **Distributed conflict:** Per‑process `local_set` breaks cross‑node dedup; duplicates/holes become non‑deterministic.
- **Memory pressure:** Python `set` overhead is high (20–200 bytes/URL). Scales to hundreds of MB per worker; multiplied across the fleet.
- **Lifecycle:** No TTL/eviction; long‑running spiders leak memory. GC pressure causes latency spikes.

**Decision:** **Reject** as proposed.

**Alternatives:**
- ✅ **Bloom filter / Scalable BF** (local, capped FP rate) backed by Redis for cross-node consensus.
- ✅ Keep Redis (or KeyDB/ElastiCache) as **source of truth**; allow **read‑through local bloom** for latency.
- ✅ Consider **Kafka + RocksDB state store** (Flink/Faust style) for canonical dedup in multi‑cloud deployments.

---

## 2) ⚠️ Logging full `request.headers` (Cookies/Auth) on 403/500
**Concerns:**
- **Security/PII:** Cookies often contain session tokens; Auth headers may carry API keys. Raw logging may breach GDPR/CCPA + internal policies.
- **Operational risk:** Shared text files in multi‑tenant runners can leak secrets; file contention under 403 storms can degrade I/O and the reactor.
- **Volume:** Burst errors → disk flood; also noisy for on-call.

**Decision:** **Reject** as proposed.

**Alternatives:**
- ✅ Structured logging (JSON) with **redaction** (mask tokens); central sink (CloudWatch/Stackdriver/Datadog).
- ✅ **Sampling** (e.g., 1% of 4xx/5xx) plus toggle via settings/feature flag.
- ✅ Log **request fingerprint, proxy id, UA, challenge type, response snippet (first 1–2 KB)** instead of raw headers.
- ✅ Use Scrapy signals (`spider_error`, `response_status_count`) and a thread‑safe queue to forward sanitized payloads.

---

## 3) 🔒 Blocking `pymysql` INSERT per item
**Concerns:**
- Scrapy runs on **Twisted**; blocking DB calls **freeze the reactor**. Throughput collapses at 100M+ URLs.
- Single-row synchronous inserts are expensive and brittle with network hiccups.

**Decision:** **Reject** as proposed.

**Alternatives:**
- ✅ **Async pools** (`twisted.enterprise.adbapi`, `asyncpg`, `aiomysql`) with connection pooling.
- ✅ **Batching/upserts**; buffer via **Kafka/PubSub** for durability and backpressure.
- ✅ Idempotent writes; use **transactional outbox** or downstream exactly-once where needed.
- ✅ Tie DB latency metrics into **dynamic throttling** (`CONCURRENT_REQUESTS`, adaptive delays).

---

## 4) 🧱 Absolute XPaths for extraction
**Concerns:**
- Absolute XPaths (`/html/body/div[1]/...`) are brittle—DOM shifts break extraction. Maintenance cost explodes across sites.

**Decision:** **Reject** as proposed.

**Alternatives:**
- ✅ Prefer **CSS selectors** or **relative XPaths** with stable anchors (`id`, `data-*`).
- ✅ Add **fallback selectors** and **schema.org/JSON-LD** parsing where available.
- ✅ Introduce **selector drift tests** (`tests/spiders/fixtures`) to catch DOM changes early.
- ✅ Consider **ML/heuristic extractors** for high-variance retailers.

---

## Summary Table
| Proposal | Decision | Key Risk | Recommended Path |
|----------|----------|----------|------------------|
| Local `set` filter | ❌ Reject | Breaks distributed dedup; memory blowups | Bloom/Scalable BF + Redis/Kafka state store |
| Log full headers to file | ❌ Reject | PII/secrets leakage; file contention | Redacted structured logs, sampling, central sink |
| Sync `pymysql` per item | ❌ Reject | Blocks Twisted reactor; throttles throughput | Async pool, batching, Kafka buffer, idempotent writes |
| Absolute XPaths | ❌ Reject | Brittle to DOM changes | CSS/relative XPaths, multi-selector strategy, tests |

---

## Next Steps
- Draft a short **design doc** for Bloom filter sizing (FP rate, memory), Redis/Kafka alignment, and rollout plan.
- Add a **logging redaction middleware** and **sampling knob** to `settings.py`.
- Prototype **async pipeline** with metrics for queue depth and DB latency; wire into an **extension** for backpressure.
- Add **selector drift regression tests** and update `CONTRIBUTING.md` with extraction guidelines.

Appreciate the initiative—let’s iterate on the alternatives above. Happy to review a revised spike or PR.
