# [ID] — Requirements quality checklist

Fill this before landing. Check an item only when the spec text satisfies it; an unchecked item blocks landing. Copy the file to `specs/<family>/checklists/requirements.md`.

## Content quality

- [ ] No implementation detail leaks into the user stories
- [ ] Every story states a user, an outcome and a reason
- [ ] Every mandatory section is complete

## Requirement completeness

- [ ] No `[NEEDS CLARIFICATION: ...]` marker remains
- [ ] Each row is testable and unambiguous
- [ ] Each `SC-` criterion is measurable and technology-agnostic
- [ ] Acceptance scenarios cover each story
- [ ] Edge cases are listed
- [ ] Scope is bounded and dependencies are named by row ID
- [ ] Assumptions are listed

## Readiness

- [ ] Every row has a task line and a bound test or a test-spec entry
- [ ] Each story can be delivered and proven on its own

## System design (constitution Article XXXIV)

- [ ] Each new or changed served path states its peak request rate and latency budget
- [ ] Servers keep no state between requests; files go to object storage
- [ ] Each served read declares its consistency choice, and a caller reads its own write
- [ ] Every call has a timeout; retries cover retryable errors only, with backoff and jitter
- [ ] Every write request carries an idempotency key; handlers are idempotent; repeated failures go to a dead-letter queue
- [ ] Each door rate-limits per principal and answers the exhausted code with a retry time
- [ ] A failing dependency is cut off by a circuit breaker, and low-priority work is shed first
- [ ] Each cache deletes on write, expires with jitter, refills through a single flight and reports its hit rate
- [ ] Split data is placed by a stated key with consistent hashing
