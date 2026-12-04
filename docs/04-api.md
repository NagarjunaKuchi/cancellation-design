# 04 - API (`/api/v1`)

All endpoints need a Keycloak bearer token and a role from the workflow. Errors are RFC 7807 documents with a stable `code` (and `details` for field messages): `VALIDATION`, `NOT_ALLOWED_IN_STATUS`, `STALE_VERSION`, `GUARD_FAILED`, `DOCUMENTS_REQUIRED`, `ALREADY_OPEN`, `NO_ASSIGNEE_AVAILABLE`, `FORBIDDEN`, `NOT_FOUND`, and others.

| Method and path | Purpose |
|---|---|
| `GET /me` | caller id, name, logical roles |
| `POST /cases` | stop-list a NIN/AIN. Header `Idempotency-Key`. Body: `idType, idValue, dateOfBirth?, reasonCode, reasonComment?, requestingEntity, requestingEntityOther?, contact*?, documentIds[], termsAccepted` |
| `GET /cases?q=` | exact search by application number or NIN/AIN (only cases the caller may see) |
| `GET /cases/{appId}` | header, stages, history, documents, and the actions available to the caller (with disabled reasons, field schema, required documents) |
| `POST /cases/{appId}/actions` | `{action, expectedVersion, comment?, data?, documentIds?}`. One endpoint for every workflow action |
| `GET /queues`, `GET /queues/{code}/cases?page&size` | work queues with counts; list masks NIN/AIN |
| `POST /documents` (multipart `file`, `docType`) , `GET /documents/{id}/content` | upload as staged, attached on the action that uses it; download needs access to the case |
| `GET /workflow`, `GET /ref-data/{type}` | active definition and reference data for the UI |
| `GET /admin/workflow/versions`, `POST /admin/workflow/validate`, `POST /admin/workflow/drafts`, `POST /admin/workflow/{v}/publish`, `POST /admin/workflow/{v}/copy-to-draft` | workflow management (administrator) |
| `PUT /admin/ref-data/{type}/{code}` | create or change reference data (administrator) |
| `GET /reports/guest-token?dashboard=` | Superset guest token (supervisor, director, administrator, auditor) |

Health: `/actuator/health/liveness`, `/actuator/health/readiness` (public). Metrics: `/actuator/prometheus` (administrator).

The earlier 52-endpoint design collapsed into these: all per-action endpoints are `POST /cases/{appId}/actions`; all list screens are queues.

An OpenAPI document is not generated yet (listed in 10-status).
