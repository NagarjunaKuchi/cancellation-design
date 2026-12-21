# 10 - Status and remaining work

Last updated 05-Dec-2026.

## Verified (by running)
* Migrations V1-V3 apply on PostgreSQL 16.15 (also in the service tests, which build their schema from the same `db/` scripts); constraints, append-only log, reporting grants behave as designed.
* Service: persistence is Spring Data JPA; Hibernate validates all entities against the script-built schema at startup. The jar boots against a non-default `DB_SCHEMA`. 22 automated tests pass (6 validator unit tests; 12 workflow integration tests on PostgreSQL covering intake, round-robin, duplicate open case, idempotency, validation, assignment/stale-version rules, notice/extension/auto-expiry timer, district return to owner, escalation, cancellation, reversal with and without re-registration, queues and admin reassignment, outbox delivery, immutable events; 4 API security tests).
* UI: production build succeeds; 4 unit tests pass.

## Not verified / not done
| Item | State |
|---|---|
| NIRA ID Repository adapters (`INTEGRATION_MODE=nsis`) | built (2026-12-18) for validate NIN, details with history and deactivate, using NIRA's cookie login (credentials from `NSIS_*` environment, token cached, one re-login on 401/403). Tested against a local fake only: NIRA's response shapes, status words, date formats, the `registrationId` value and the AIN identifier format are unverified (all configurable). **No NIRA API yet for set/clear stop-list, re-activate and status push**: they fail (outbox retries) or, with `NSIS_UNSUPPORTED=skip`, are skipped with a warning. IDA is not covered. |
| SMS / e-mail adapter | built (2026-12-16) for MOSIP kernel-notification-service; tested against a local fake only. Not run against NIRA's service: auth scheme, roles, ids unverified; success = accepted, not delivered |
| S3/MinIO document adapter | built (2026-12-16): single bucket, UUID keys, server-side encryption. Tested against LocalStack only (MinIO could not be pulled in the sandbox); real MinIO and encryption at rest **not verified**. Retention rule and bucket lifecycle still to decide |
| Dev stack (`deploy/up.sh`) | extended (2026-12-16) with MinIO (SSE-S3), a dev notifier and an auto-created Superset dashboard with Reports on. Checked in the sandbox: a case submitted through the UI stored two objects under `cases/`, reported `AES256` server-side encryption, and the on-disk files held no readable PDF text; an interview SMS reached the notifier. The official MinIO images were withdrawn from quay.io / Docker Hub, so the dev default is `cgr.dev/chainguard/minio:latest` (a third-party build, unpinned; override with `MINIO_IMAGE`). The service has not been run against NIRA's own object store |
| Database scripts instead of Flyway (2026-12-21) | Flyway is removed. All DDL and DML are in `cancellation-service/db/` (`00`-`07`, plain SQL) with `db/README.md` and `db/tools/run.sh` / `run.ps1`; a person runs them once, in order. Verified: scripts run clean on an empty schema (also a dedicated one), a second run is refused, the service starts on that schema and refuses an empty one, dev stack creates the database from the same files on first start, 75 service tests pass. **Not verified: a run on NIRA's own dev PostgreSQL.** Databases built earlier by Flyway already contain everything up to `07`. |
| BRD gap fixes (2026-12-18) | Cases are no longer lost when no officer is active (kept unassigned, picked up automatically); district returns go to the referrer; reassignment moves the case owner and a departed officer is skipped; clear sends `CLEAR_STOPLIST` (stub only until NIRA's call is known); `cs_case.created_by_name` added (V7). Tests: 46 service tests, 0 failures; Postman 144 requests / 261 assertions, 0 failed; E2E 139 run, 136 passed - the 3 failures are out-of-date expectations in the E2E suite (Flyway list 1-3, index count across leftover test schemas, document key format), not workflow behaviour. Not done: Schedule Interview date picker (needs reproduction steps), queue for unassigned cases |
| Keycloak directory adapter against NIRA's realm | written, never run (token validation against the demo realm was run) |
| Superset embedding, guest tokens, dashboards | written, never run; no dashboards authored |
| UI against a live service/Keycloak; browser tests (Playwright) | not run |
| One-command compose stack (`deploy/up.sh`), Kubernetes manifests | **Run once in a sandbox** (pre-built service jar and UI `dist` copied into the images because the sandbox could not reach the Maven/npm proxies from inside builds): all containers healthy; Keycloak realm import and password login; `/me`; intake, assignment, notice, stale-version 409, cancellation to CANCELLED; outbox stubs SENT; reporting role isolation; Superset registers the read-only database. **Not verified:** the real service/UI Dockerfile builds, `up.sh` on a clean machine, browser login (PKCE) through the UI, Superset dashboards/guest tokens, `DIRECTORY_TYPE=keycloak`, Kubernetes manifests |
| OpenAPI document | not generated |
| Event archival job, backup/restore, DR | not built / not configured |
| Load and performance testing | not done; no capacity claim is made |
| Security review, penetration test, accessibility audit, DPIA | not done (see 05) |
| Observability stack (dashboards, alert rules, tracing backend) | metrics exposed only |
| Workflow editor in the UI | JSON editor with validation only |

Effort for the remaining items has not been estimated; the earlier estimate belonged to the first design and no longer applies.
