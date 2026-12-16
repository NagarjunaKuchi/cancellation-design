# 10 - Status and remaining work

Last updated 05-Dec-2026.

## Verified (by running)
* Migrations V1-V3 apply on PostgreSQL 16.15 (also through Flyway in the service tests); constraints, append-only log, reporting grants behave as designed.
* Service: persistence is Spring Data JPA; Hibernate validates all entities against the Flyway-built schema at startup. The jar boots against a non-default `DB_SCHEMA`. 22 automated tests pass (6 validator unit tests; 12 workflow integration tests on PostgreSQL covering intake, round-robin, duplicate open case, idempotency, validation, assignment/stale-version rules, notice/extension/auto-expiry timer, district return to owner, escalation, cancellation, reversal with and without re-registration, queues and admin reassignment, outbox delivery, immutable events; 4 API security tests).
* UI: production build succeeds; 4 unit tests pass.

## Not verified / not done
| Item | State |
|---|---|
| MOSIP / ID Repository / IDA adapters | only ports and log-only stubs; **required before go-live** |
| SMS / e-mail adapter | built (2026-12-16) for MOSIP kernel-notification-service; tested against a local fake only. Not run against NIRA's service: auth scheme, roles, ids unverified; success = accepted, not delivered |
| S3/MinIO document adapter | built (2026-12-16): single bucket, UUID keys, server-side encryption. Tested against LocalStack only (MinIO could not be pulled in the sandbox); real MinIO and encryption at rest **not verified**. Retention rule and bucket lifecycle still to decide |
| Dev stack (`deploy/up.sh`) | extended (2026-12-16) with MinIO (SSE-S3), a dev notifier and an auto-created Superset dashboard with Reports on. Checked in the sandbox with LocalStack standing in for MinIO: submit stored two objects under `cases/`, an interview SMS reached the notifier, the dashboard id was fixed and the config served to the UI. **The MinIO container itself was not started** (image not pullable there): image tag and KMS settings unverified |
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
