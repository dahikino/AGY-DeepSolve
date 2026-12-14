# Domain Pack — Backend, APIs, Databases, Auth & Distributed Systems

Load this pack **only** when working on web backends, microservices, protocol clients/servers, databases, auth flows, or distributed workflows.

## 1. Wire Protocols, External Specs & Pagination
- **Authoritative Spec First**: Compare HTTP methods, endpoint versions, SOAP actions, OpenAPI/Protobuf/GraphQL schemas, bitmasks, and error codes against the real upstream spec or reference implementation — never trust an internal mock edited in the same commit.
- **Pagination & Sorting**: Verify ascending/descending order, tie-breakers, cursor stability under concurrent writes, and empty/partial final pages. Never classify transient server faults (HTTP 500, DB timeouts, rate limits) as "end of pagination" or "not found".
- **Response Caps & Timeouts**: Enforce bounded response sizes and separate connect / upload / header / read timeouts across **every** HTTP client or connection pool in the codebase (including proxy clients and secondary transports).

## 2. Idempotency, Retries & Distributed State
- **Non-Replayable Writes**: Never blindly retry non-idempotent mutations after a connection reset or read timeout without an idempotency key or server-side reconciliation check.
- **Split-Brain & Multi-Step Atomicity**: Trace crashes between step 1 (external commit / queue publish / payment / remote push) and step 2 (local DB write / state transition / cleanup). Require outbox/saga reconciliation or explicit idempotent resume.
- **Database Migrations**: Verify expand-contract compatibility (old code + new schema during rolling deploys), lock duration on large tables (`CREATE INDEX CONCURRENTLY`), backfill resumability, and downgrade/rollback behavior.

## 3. Authentication, Authorization & Fail-Closed Security
- **Fail-Closed Policy Evaluation**: Empty, truncated, or unrecognized policy payloads must deny or error — never silently override or mask active rules.
- **Auth Precedence & Cross-Origin Leaks**: Audit exact precedence between explicit CLI/request credentials, environment variables, cached tokens, and ambient SSO; strip `Authorization` headers across cross-origin redirects; forbid sending credentials over cleartext `http://` probes.
- **Secret Hygiene**: Redact secrets from logs, crash dumps, and error messages across all input vectors (flags, env vars, stdin, headers) without corrupting ordinary text via naive short-substring replacement.
- **Multi-Leg Auth Protocols (NTLM/Kerberos/OAuth/PKCE)**: Verify `state`/nonce validation before token exchange, callback timeouts, and avoid resending full request bodies on intermediate handshake legs.
