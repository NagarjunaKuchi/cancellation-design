# 10 - Status and remaining work

Last updated 05-Dec-2026.

## Verified (by running)
* Migrations V1-V3 apply on PostgreSQL 16.15 (also through Flyway in the service tests); constraints, append-only log, reporting grants behave as designed.
* Service: persistence is Spring Data JPA; Hibernate validates all entities against the Flyway-built schema at startup. The jar boots against a non-default `DB_SCHEMA`. 22 automated tests pass (6 validator unit tests; 12 workflow integration tests on PostgreSQL covering intake, round-robin, duplicate open case, idempotency, validation, assignment/stale-version rules, notice/extension/auto-expiry timer, district return to owner, escalation, cancellation, reversal with and without re-registration, queues and admin reassignment, outbox delivery, immutable events; 4 API security tests).
* UI: production build succeeds; 4 unit tests pass.

## Not verified / not done
| Item | State |
|---|---|
| MOSIP / ID Repository / IDA / SMS / e-mail adapters | only ports and log-only stubs; **required before go-live** |
| S3/MinIO document adapter | not built (local filesystem only) |
| Keycloak directory adapter and token flow against NIRA's realm | written, never run |
| Superset embedding, guest tokens, dashboards | written, never run; no dashboards authored |
| UI against a live service/Keycloak; browser tests (Playwright) | not run |
| Docker images, one-command compose stack (`deploy/up.sh`), Kubernetes manifests | written; compose file validated with `docker compose config` only; nothing built or started (no Docker daemon or cluster available) |
| OpenAPI document | not generated |
| Event archival job, backup/restore, DR | not built / not configured |
| Load and performance testing | not done; no capacity claim is made |
| Security review, penetration test, accessibility audit, DPIA | not done (see 05) |
| Observability stack (dashboards, alert rules, tracing backend) | metrics exposed only |
| Workflow editor in the UI | JSON editor with validation only |

Effort for the remaining items has not been estimated; the earlier estimate belonged to the first design and no longer applies.
