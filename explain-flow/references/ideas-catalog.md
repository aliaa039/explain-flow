# Ideas catalog: beginner wording

Use these as a starting point for `ideas[].plain`. Always add a `here` that points at the real code.

| Idea | Plain words for a beginner | Typical failure it protects against |
|---|---|---|
| Single Responsibility | Each class does one job, like each worker in a kitchen having one station. When one job changes, you only touch one place. | A change in one area breaking an unrelated one |
| Encapsulation | Hide the details behind a small door. Callers use the door (a method) and never reach inside. | Callers depending on internals that later change |
| Interface / Strategy pattern | Define *what* is needed ("send an email") separately from *how* (SES, SMTP). Swap the how without touching callers. | Being locked to one vendor; hard testing |
| Dependency Injection | A class gets the tools it needs handed to it instead of building them itself. | Hard-to-test code; hidden coupling |
| Asynchronous messaging / Queue | Instead of doing slow work now, drop a note in a mailbox and let a worker do it later. The caller doesn't wait. | Slow or broken downstream service blocking users |
| Producer–Consumer | One side writes work (producer), another side reads and does it (consumer). They never call each other directly. | Tight coupling; traffic spikes |
| At-least-once delivery | The mailbox promises every note arrives *at least* once, so sometimes it arrives twice. | Lost messages (in exchange you must handle duplicates) |
| Idempotency / Idempotency key | Doing the same thing twice has the same effect as doing it once. A unique ticket number lets you spot repeats. | Duplicate charges, duplicate emails |
| Retry with redelivery | If something fails, try again later instead of giving up. | Temporary outages becoming permanent failures |
| Backoff | Wait a bit (often longer each time) before retrying, so you don't hammer a sick service. | Retry storms, log floods |
| Dead-letter queue (DLQ) | After N failed tries, move the message to a separate "problem" box for humans to inspect. | One bad message retried forever |
| Poison message | A message that can never succeed (broken data). Retrying is pointless, so remove it. | Endless retries |
| Fail fast / Validation | Check input at the door and reject bad data immediately. | Bad data travelling deep and failing confusingly |
| Long polling | Ask "anything new?" and wait up to N seconds for an answer, instead of asking every millisecond. | Wasted requests and cost |
| Caching | Remember an answer you already looked up so you don't ask again. | Repeated slow lookups |
| Cache invalidation | Forget the remembered answer when it might be wrong. | Using stale data forever |
| Upsert | "Insert, or update if it already exists" in one database statement. | Race conditions between check and insert |
| Check-then-act race | Checking a condition then acting on it in two steps; something can change in between. | Two workers both thinking they're first |
| Graceful shutdown | On stop, finish or hand back in-flight work cleanly. | Half-done work during deploys |
| Self-healing setup / Idempotent infrastructure | On start, create what's missing; safe to run many times. | Service failing because a setup script didn't run |
| Feature flag / Config toggle | Behaviour switched by configuration, not code changes. | Needing a redeploy to change environments |
| Least data / Privacy by design | Don't log or store secrets (tokens, links) you don't need. | Leaked credentials in logs |
| Observability | Logs/metrics with ids so you can follow one request. | Not knowing what happened in production |
| Circuit breaker | After many failures, stop calling a broken service for a while. | Cascading failures |
| Rate limiting | Cap how fast you do something. | Being banned or overloading a dependency |
| Transactional outbox | Save "send this" in the same DB transaction as the business change, then publish it. | Business saved but message lost (or the reverse) |
