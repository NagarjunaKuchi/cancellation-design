# 01 - Architecture

## Components

```mermaid
flowchart LR
  user[Browser] --> ui[cancellation-ui<br/>Angular, nginx]
  ui -->|Bearer JWT| api[cancellation-service<br/>Spring Boot, stateless]
  ui -. embedded .-> ss[Apache Superset]
  api -->|Spring Data JPA| pg[(PostgreSQL 16)]
  api -->|guest token| ss
  ss -->|cs_reporting, views only| pg
  api -->|admin API, service account| kc[Keycloak]
  user -->|OIDC PKCE| kc
  api -. outbox .-> mosip[MOSIP / ID Repository / IDA<br/>NOT IMPLEMENTED]
  api -. outbox .-> notif[SMS / e-mail<br/>NOT IMPLEMENTED]
  api --> store[Document store<br/>local FS; S3 port not implemented]
```

## Service structure (single deployable, layered)

A request goes controller, service interface, implementation, Spring Data repository. Controllers hold no business logic.

| Package | Responsibility |
|---|---|
| `web` | REST controllers: bind the request, call one service, return a DTO; `@CurrentActor` injects the authenticated caller |
| `service` | Service interfaces: `CaseService`, `ActionService`, `QueueService`, `DocumentService`, `WorkflowService`, `WorkflowAdminService`, `ReferenceDataService`, `AssignmentService`, `CaseHistoryService`, `OutboxService`, `TimerService`, `ReportService`, `CaseAccessPolicy` |
| `service.impl` | Implementations. `ActionServiceImpl` is the workflow engine and the only code that changes a case |
| `repository` | Spring Data JPA repositories (derived queries, JPQL, Specifications for queues). Native SQL only where JPA has no equivalent: `FOR UPDATE SKIP LOCKED`, advisory locks, the application-number function, partition upkeep |
| `domain` | JPA entities, validated against the schema built by the `db_scripts/nira_cancellation` scripts at startup (`ddl-auto: validate`) |
| `dto` | request and response records; entities never leave the service layer |
| `scheduler` | triggers for outbox delivery and timers; the work is in the services |
| `workflow` | typed definition model and validator |
| `integration`, `storage` | outbound ports (`Gateways`, `UserDirectory`, `ObjectStore`) and their adapters (static/Keycloak directory; log-only stubs; local filesystem) |
| `security`, `common` | JWT to logical roles, CORS, headers; problem responses, correlation id |

## Key decisions

1. **Config-driven workflow.** Nothing in the engine names a status, stage or role. The definition is JSON in the database; cases pin the version they started on, so publishing never alters running cases. Rollback = copy an old version to a draft and publish it.
2. **Few tables.** Eight tables (plus partitions). Stage-specific fields live in JSON on a generic stage record and are validated against the field schema in the workflow definition. Columns exist only for what is queried (status, assignee, owner, due date, ids). The owning Legal Officer (to whom district and other referrals return) is stored in `owner_*` columns so the OWNED queue is an indexed query.
3. **Audit and history in one append-only table**, partitioned monthly, immutable by trigger, archived (not purged) per retention. Comments live on the event and the stage record, so archiving events never loses the current stage's comments.
4. **Concurrency and idempotency.** Case row is locked for every action; `expectedVersion` rejects stale writes; creation accepts an `Idempotency-Key`; one open case per NIN/AIN is a database constraint. Assignment cursor and outbox claiming use row locks (`PESSIMISTIC_WRITE`, `SKIP LOCKED`), so several pods agree. The case entity also carries a JPA `@Version`, a second guard against lost updates.
5. **Transactional outbox** for ID-system calls and notifications: written in the case transaction, delivered afterwards with retry, back-off and a dead state. Handlers must be idempotent (at-least-once).
6. **Stateless pods.** All state is in PostgreSQL (and the document store). Timers run from a scheduled job guarded by a transaction-scoped advisory lock, so any number of pods is safe.
7. **Reporting by views.** Superset reads four views through a role that cannot see tables; the views hold no NIN/AIN or contact data.

## What is not built

Real MOSIP/ID Repository/IDA, SMS and e-mail adapters; S3/MinIO adapter; the legal-hold and archival jobs for old event partitions. See 10-status.
