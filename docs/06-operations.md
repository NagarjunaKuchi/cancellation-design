# 06 - Operations

**Configuration** is environment-based (see the service README). **Probes:** liveness and readiness under `/actuator/health`. **Scaling:** pods are stateless; set `replicas >= 2` and use the HPA in `deploy/k8s`. Database pool defaults to 20 per pod: keep `replicas x pool` below PostgreSQL `max_connections` (or add PgBouncer).

**Metrics** (Prometheus, `/actuator/prometheus`): standard JVM/HTTP/Hikari, plus `cancellation.outbox.pending`, `cancellation.outbox.dead`, `cancellation.outbox.sent|failed{kind}`, `cancellation.timer.fired|failed{stage}`. **Suggested alerts:** outbox dead > 0; outbox pending growing for 15 min; timer failures > 0; readiness failing; HTTP 5xx rate; DB pool saturation. Thresholds are for NIRA to set.

**Logs** carry a correlation id (`X-Correlation-Id`, generated if absent, echoed in the response and written to each event). No NIN/AIN, contact data or comment text is logged by the service.

**Jobs:** `TimerService` (triggered every 5 minutes by the scheduler) fires `onExpiry` actions of elapsed stage timers and ensures 12 months of event partitions. `OutboxService` delivers every 5 seconds; failed rows back off up to an hour and become `DEAD` after 8 attempts (requeue by setting `state='PENDING'` after fixing the cause).

**Backup and recovery:** PostgreSQL is the system of record (plus the document store). Backup schedule, PITR, RPO/RTO are NIRA decisions; none are configured here.

**Archival:** event partitions are monthly. Detach/archive per NIRA's retention rule (the 7-year setting is a placeholder). No automated archival job exists yet.

**Release:** Flyway migrations are forward-only; the workflow is versioned separately so most business changes need no release. Rollback of code is a redeploy; rollback of a workflow is copy-to-draft + publish.

**Runbook starters**
* A case is stuck: open it, read the history and "available actions" (disabled reasons are shown). A wrong assignee: administrator `ADMIN_REASSIGN`.
* `NO_ASSIGNEE_AVAILABLE`: no user holds the role (or unit) in Keycloak; fix the realm, retry.
* Timer did not fire: check `cancellation.timer.failed` and logs; the next run retries.
