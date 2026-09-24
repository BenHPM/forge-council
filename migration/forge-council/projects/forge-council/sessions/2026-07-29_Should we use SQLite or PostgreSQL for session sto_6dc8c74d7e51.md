# Should we use SQLite or PostgreSQL for session storage?

- **ID:** 6dc8c74d7e51
- **Date:** 2026-07-29T23:09:38.469369
- **Mode:** standard
- **Rounds:** 1
- **Members:** SystemArchitect, TheOpponent

---

## Round 1

### [SystemArchitect]

## Position
Conditional — Disagree with SQLite for this use case unless session volume is trivially small and single-node forever.

## Reasoning

**SQLite's fundamental mismatch with session storage patterns:**
- Session stores are write-heavy, concurrent, and latency-sensitive. SQLite's file-level locking serializes writes; even moderate concurrent load creates lock contention and unpredictable latency spikes.
- Session data is ephemeral, high-churn, and often horizontally scaled — opposite of SQLite's strengths (single-node, low-write, stable schema).

**PostgreSQL fits the actual requirements:**
- Row-level locking handles concurrent session mutations without head-of-line blocking.
- Connection pooling (PgBouncer) and read replicas scale with user growth.
- Native JSONB handles session attributes without schema migrations; `VACUUM` reclaims churned space automatically.
- Existing operational tooling (backups, monitoring, PITR) applies directly.

**Coupling & Cohesion concern:** Choosing SQLite to "avoid operational overhead" couples session storage to application host filesystem, complicating horizontal scaling later. This is an irreversible decision that becomes painful to unwind.

**Scalability Ceiling:** SQLite hits ceiling at single-node I/O limits with no graceful degradation path. PostgreSQL ceiling is 10x+ higher with clear expansion paths.

## Key Concerns

1. **Concurrency model mismatch** — SQLite's WAL mode still serializes writers; session invalidation storms (logout-all, security incidents) create thundering herd on lock.
2. **Failure containment** — SQLite file corruption loses all sessions. PostgreSQL's crash recovery and replication contain blast radius.
3. **Tech debt trajectory** — "We'll migrate later" rarely happens; session storage migration requires zero-downtime key migration and dual-write period.

## Conditions

Position shifts to **Agree with SQLite** if:
- Guaranteed <1000 active sessions, single application process, no horizontal scaling path ever, and team has zero PostgreSQL operational capacity.
- Or: SQLite is used as ephemeral local cache with PostgreSQL as source-of-truth, with documented 48-hour TTL and reconstruction path.

Otherwise, PostgreSQL default. Consider Redis/Memcached instead if pure TTL-based session semantics suffice — simpler than either, purpose-built for this access pattern.

### [TheOpponent]

## Position
**Flawed but salvageable** — The question is a false dichotomy; the correct answer depends entirely on unstated operational constraints that have not been specified.

## Critical Flaws

1. **False Equivalence of Failure Modes**: SQLite locks at the database file level under write contention. PostgreSQL handles concurrent writes with MVCC. The proposal to compare them ignores that session storage has a specific write pattern (high-frequency, small payload, fire-and-forget) that exposes SQLite's single-writer bottleneck immediately at modest scale.

2. **Operational Inversion**: Session stores should be ephemeral, but both options persist to disk by default. You're solving a data structure problem with a persistent relational database — this is over-engineering for what is fundamentally a key-value cache problem.

3. **Recovery Complexity**: PostgreSQL introduces operational overhead (connection pooling, VACUUM, replication setup) for data that is disposable by definition. If sessions can be safely invalidated on restart, neither option is correct — Redis/Memcached is the standard.

## Unstated Assumptions

- **Session durability requirements**: Are sessions valid after a server restart? If no, disk persistence is unnecessary overhead.
- **Horizontal scaling intent**: Are you running multiple application instances? SQLite cannot be shared across nodes without network filesystem hacks, which introduce their own corruption risks.
- **Write concurrency volume**: What is the peak concurrent login/logout rate? SQLite degrades non-linearly under write contention.

## Salvage Conditions

1. **Use SQLite only if**: Single-node deployment, <100 concurrent session writes/second, and you need zero operational setup. Accept that scaling requires migration.

2. **Use PostgreSQL only if**: Sessions must survive application restarts, you already have PostgreSQL in your infrastructure, and you need ACID guarantees for session data (e.g., financial/audit requirements).

3. **Better alternative**: Use Redis with TTL if sessions are ephemeral and you need horizontal scaling. Use the right tool for the semantics, not the one you're familiar with.

## Synthesis

## Summary

The discussion centers on whether SQLite or PostgreSQL should serve as session storage, with both participants largely agreeing this is a flawed framing. The core tension is between operational simplicity (SQLite), operational maturity (PostgreSQL), and semantic correctness (neither — use a cache). SystemArchitect argues PostgreSQL is the safer default given irreversible coupling risks, while TheOpponent insists the question itself reveals unstated requirements that must be resolved first, with Redis/Memcached as the likely correct answer for typical ephemeral session semantics.

---

## Areas of Agreement

- **SQLite is inappropriate for most real-world session storage**: Both agree its file-level locking creates concurrency bottlenecks under write-heavy session patterns, and its single-node constraint blocks horizontal scaling.
- **PostgreSQL is overkill for pure ephemeral sessions**: Both identify that disk persistence, connection management, and vacuum overhead are unnecessary if sessions are disposable.
- **Redis/Memcached is likely the correct answer**: Both independently recommend purpose-built key-value caches with TTL semantics as the standard solution for typical session storage.
- **Migration from SQLite is painful**: Both warn against "we'll migrate later" assumptions, noting zero-downtime session migration requires dual-write complexity.
- **The question lacks critical constraints**: Both identify unstated requirements (durability needs, scaling intent, write volume, existing infrastructure) as blocking a definitive answer.
- **SQLite salvage conditions are narrow and similar**: Both converge on nearly identical thresholds: single-node, <100-1000 sessions, zero operational capacity, with explicit acceptance of future migration.

---

## Key Trade-offs

| Dimension | SystemArchitect | TheOpponent | Resolution |
|-----------|-----------------|-------------|------------|
| **Default recommendation** | PostgreSQL as conservative default to avoid irreversible coupling | Reject defaults; demand requirements first | TheOpponent's epistemic stance is more rigorous but less actionable; SystemArchitect's "default to safe" has merit in organizational contexts where requirements gathering stalls |
| **Operational overhead framing** | PostgreSQL overhead is acceptable cost for optionality | PostgreSQL overhead is wasteful for disposable data | Both valid: overhead is wasteful *if* sessions are truly ephemeral, but SystemArchitect correctly notes that "ephemeral" assumptions often prove false in production (security incidents, audit requirements) |
| **Failure mode severity** | SQLite file corruption = total session loss; PostgreSQL replication contains blast radius | Both persist to disk unnecessarily; restart invalidation is feature not bug | TheOpponent's point holds only if restart invalidation is *acceptable* — this is a business requirement, not technical. SystemArchitect's concern about hidden durability needs is pragmatically validated by industry experience. |
| **Coupling as risk** | SQLite couples to host filesystem, blocking horizontal scaling | Any choice couples; question is which constraints to accept | SystemArchitect's coupling analysis is more specific and actionable. TheOpponent's "all choices couple" is true but deflects from the particular severity of SQLite's filesystem coupling. |

**Genuine disagreement**: SystemArchitect treats PostgreSQL as a reasonable session store; TheOpponent treats this as category error. TheOpponent is semantically correct (sessions are cache-shaped), but SystemArchitect is operationally realistic (teams often lack cache infrastructure, and "session" scope creeps to include durable user state).

---

## Recommendation

**Use Redis or Memcached with explicit TTLs as the default. Fallback to PostgreSQL only if session data must survive cache restart or requires ACID semantics. Reject SQLite unless all three conditions hold: single-node forever, <100 concurrent writes, and zero infrastructure for any alternative.**

**Confidence: High**

**Conditions:**
- Session data is reconstructible from source-of-truth (user re-authenticates, state rebuilds from persistent store)
- Peak write volume fits cache throughput (typically >10K ops/sec for single Redis node)
- Team has operational capacity for cache deployment, or existing managed service (ElastiCache, Redis Cloud) is available

If Redis is operationally infeasible and sessions must be durable: **PostgreSQL with JSONB, connection pooling, and documented 12-month re-evaluation of cache migration.**

If even PostgreSQL is operationally infeasible: **SQLite with explicit 48-hour TTL, documented "migration required" technical debt ticket, and monitoring on write latency/lock waits.**

---

## Action Items

| Owner | Action | Deadline |
|-------|--------|----------|
| Product/Security | Define session durability requirements: must sessions survive application restart? Security invalidation events? | 3 days |
| Infrastructure | Assess Redis/Memcached operational capacity (managed service availability, team expertise) | 5 days |
| Engineering | If cache viable: prototype with realistic concurrency load test; measure TTL eviction behavior under memory pressure | 2 weeks |
| Engineering | If cache blocked: document why, quantify PostgreSQL vs. SQLite operational cost for actual projected scale | 2 weeks |
| Architecture Review | Establish "session storage re-evaluation" checkpoint at 10x session volume or horizontal scaling event | Ongoing |

---

## Risks

- **Neither participant addressed**: Session encryption at rest and in transit requirements; regulatory constraints (GDPR right-to-erasure implications for cache TTLs vs. immediate deletion); session affinity in multi-region deployments.
- **Unstated assumption**: Both assume session size is small (<1KB typical). Large session payloads change cache memory math and PostgreSQL TOAST behavior.
- **Hidden scope creep**: "Session storage" often absorbs nearby concerns (flash messages, CSRF tokens, temporary user state). Neither participant addressed how boundary definition prevents this.
- **SQLite WAL mode specifics**: SystemArchitect's "serializes writers" claim is slightly overstated — WAL mode allows *one* writer at a time with brief lock holds, not full serialization. The practical difference is small but could matter at TheOpponent's <100 writes/sec threshold.
- **PostgreSQL vacuum churn**: Neither addressed that high session churn with JSONB creates specific vacuum pressure patterns distinct from typical table workloads; `autovacuum` tuning may be non-trivial.
