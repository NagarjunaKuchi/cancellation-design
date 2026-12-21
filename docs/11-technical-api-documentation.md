# NIRA Cancellation Services API — Technical API Development Document

| | |
|---|---|
| Service | `cancellation-service` (Spring Boot 4.2.0, Java 21, per `pom.xml`) |
| Service version | `0.1.0-SNAPSHOT` (`pom.xml`) |
| API version | `v1` (URL prefix `/api/v1`) |
| Repository | `github.com/NagarjunaKuchi/cancellation-service` (code); `cancellation-design` (docs, deployment); `cancellation-ui` (Angular client) |
| Basis | Read from the source code of the service, the seeded workflow `workflow-v1.json`, the Flyway migrations, and calls actually executed against the one-command stack in a sandbox on 2026-12-15. |
| Status | Not production-verified. See §19 for what is missing, risky or not verified. |

**How to read this document.** Statements marked **[implemented]** come from source code. Statements marked **[observed]** were seen in a real call to the running stack. Statements marked **[recommendation]** or **[not implemented]** are not existing behaviour. Where something could not be verified it says **[not verified]**. Nothing here is taken from the endpoint names alone.

---

## 1. API Overview

| Attribute | Value |
|---|---|
| API name | NIRA NSIS Cancellation Services API |
| Description | REST API to submit stop-listing requests for an NIN or AIN, move each case through a configurable review/notice/cancellation/reversal workflow, attach supporting documents, and administer the workflow and reference data. |
| Business purpose | Stop-list and cancel National Identification Numbers (NIN) and Alien Identification Numbers (AIN) under a controlled, auditable process (per the project's BRD; the BRD itself is not in this repository). |
| Technical purpose | Stateless HTTP service holding case state in PostgreSQL. The workflow (statuses, stages, actions, queues, roles, timers) is data in `cs_workflow_config`, not code. |
| API version | `v1`. No other version exists. |
| Base URL | Path prefix `/api/v1`. **No environment URL has been provided or verified.** In the one-command stack the UI container's nginx proxies `/api/` to the service, so the base URL is `http://localhost:4200/api/v1`. The service listens on port 8080 inside the Docker network and that port is not published by the compose file. |
| Supported environments | Only the local Docker Compose stack and a sandbox copy of it have been run. Dev/test/UAT/production environments: **none defined or verified.** |
| API consumers | The Angular UI (`cancellation-ui`). Apache Superset does not call this API; it reads reporting views in the database (§8). No other consumer exists in the repository. |
| Authentication | OAuth 2.0 bearer JWT, validated as an OAuth2 resource server (`SecurityConfig.chain`). Keycloak is the issuer. |
| Authorization | Three layers: (1) URL rules in `SecurityConfig`; (2) logical workflow roles mapped from Keycloak realm roles (`ActorResolver`); (3) per-action roles, assignment rules and case-visibility rules in the service layer. Details in §11. |
| Protocol | HTTP/1.1, REST, JSON. TLS is not terminated by the service **[not verified for any real environment]**. |
| Content types | Requests: `application/json`; `multipart/form-data` for document upload. Responses: `application/json`; errors `application/problem+json`; document download uses the stored type (`application/pdf`, `image/png`, `image/jpeg`). |
| API dependencies | PostgreSQL 16 (state, Flyway migrations); Keycloak (token validation via JWKS; optional user directory via admin API); local filesystem object store; Superset REST API (guest tokens only). |
| Related microservices | None. The UI is a separate deployable. |
| External system dependencies | MOSIP / ID Repository / IDA (identity lookup, stop-list, deactivate, reactivate, status push), SMS and e-mail. **All are log-only stubs in this build** (`integration/StubGateways.java`, enabled by `cancellation.integration.mode=stub`). No real ID record is changed by any call. |

---

## 2. API Inventory

All paths are relative to the host. `Auth` = valid bearer JWT required. Roles are logical workflow roles (see §6.3 and §11.4).

### 2.1 Session

| API name | Method | Endpoint | Controller → method | Purpose | Auth | Authorization | Request | Response | Dependencies |
|---|---|---|---|---|---|---|---|---|---|
| Who am I | GET | `/api/v1/me` | `CaseController.me` | Caller identity and logical roles | Yes | Any role in the active workflow | — | `Me` | Active workflow (role mapping) |

### 2.2 Cases

| API name | Method | Endpoint | Controller → method | Purpose | Auth | Authorization | Request | Response | Dependencies |
|---|---|---|---|---|---|---|---|---|---|
| Submit stop-listing | POST | `/api/v1/cases` | `CaseController.create` | Create a case, assign it, start review | Yes | Roles in workflow `intake.roles` (v1: `STOPLIST_SUBMITTER`, `LEGAL_OFFICER`) | `CreateCaseRequest`, header `Idempotency-Key` | `CaseOutcome` (201) | DB, user directory, identity lookup (stub), outbox |
| Search cases | GET | `/api/v1/cases` | `CaseController.search` | Find by application id or NIN/AIN value | Yes | Case visibility rule | query `q` | `List<CaseListItem>` | DB |
| Case detail | GET | `/api/v1/cases/{applicationId}` | `CaseController.detail` | Full case file | Yes | Case visibility rule | path | `CaseDetail` | DB, workflow |
| Perform action | POST | `/api/v1/cases/{applicationId}/actions` | `CaseController.act` | Execute one workflow action | Yes | Action roles + assignment rule | `ActionCommand` | `CaseOutcome` | DB, user directory, outbox |

### 2.3 Queues

| API name | Method | Endpoint | Controller → method | Purpose | Auth | Authorization | Request | Response | Dependencies |
|---|---|---|---|---|---|---|---|---|---|
| My queues | GET | `/api/v1/queues` | `CaseController.queues` | Queues the caller may see with counts | Yes | Queue roles in workflow | — | `List<QueueSummary>` | DB, workflow |
| Queue cases | GET | `/api/v1/queues/{code}/cases` | `CaseController.queue` | One page of a queue | Yes | Queue roles in workflow | path, `page`, `size` | `PageDto<CaseListItem>` | DB, workflow |

### 2.4 Documents

| API name | Method | Endpoint | Controller → method | Purpose | Auth | Authorization | Request | Response | Dependencies |
|---|---|---|---|---|---|---|---|---|---|
| Upload document | POST | `/api/v1/documents` | `DocumentController.upload` | Stage a supporting file | Yes | Any role | multipart `file`, `docType` | `UploadResult` | DB, object store, reference data |
| Download document | GET | `/api/v1/documents/{id}/content` | `DocumentController.download` | Stream a file | Yes | Uploader (staged) or case visibility | path | file stream | DB, object store |

### 2.5 Reports

| API name | Method | Endpoint | Controller → method | Purpose | Auth | Authorization | Request | Response | Dependencies |
|---|---|---|---|---|---|---|---|---|---|
| Superset guest token | GET | `/api/v1/reports/guest-token` | `ReportController.guestToken` | Token to embed one dashboard | Yes | `LEGAL_SUPERVISOR`, `EXECUTIVE_DIRECTOR`, `SYSTEM_ADMIN`, `AUDITOR` | query `dashboard` | `GuestToken` | Superset REST API |

### 2.6 Workflow and reference data

| API name | Method | Endpoint | Controller → method | Purpose | Auth | Authorization | Request | Response | Dependencies |
|---|---|---|---|---|---|---|---|---|---|
| Active workflow | GET | `/api/v1/workflow` | `WorkflowController.activeWorkflow` | Definition used by the UI | Yes | Any role | — | `WorkflowDef` | DB (cached 5 s) |
| Workflow versions | GET | `/api/v1/admin/workflow/versions` | `WorkflowController.versions` | List versions | Yes | `SYSTEM_ADMIN` | — | `List<VersionInfo>` | DB |
| Validate workflow | POST | `/api/v1/admin/workflow/validate` | `WorkflowController.validate` | Check a definition | Yes | `SYSTEM_ADMIN` | `WorkflowDef` | `Result` | DB (reference types) |
| Save draft | POST | `/api/v1/admin/workflow/drafts` | `WorkflowController.saveDraft` | Save a draft version | Yes | `SYSTEM_ADMIN` | `WorkflowDef`, `comment` | `DraftResult` | DB |
| Publish | POST | `/api/v1/admin/workflow/{version}/publish` | `WorkflowController.publish` | Make a draft active | Yes | `SYSTEM_ADMIN` | path | `PublishResult` | DB |
| Copy to draft | POST | `/api/v1/admin/workflow/{version}/copy-to-draft` | `WorkflowController.copyToDraft` | New draft from a version | Yes | `SYSTEM_ADMIN` | path | `DraftResult` | DB |
| List reference data | GET | `/api/v1/ref-data/{type}` | `WorkflowController.refData` | Active values of one type | Yes | Any role | path | `List<RefItem>` | DB |
| Upsert reference data | PUT | `/api/v1/admin/ref-data/{type}/{code}` | `WorkflowController.upsertRefData` | Create/update a value | Yes | `SYSTEM_ADMIN` | `RefItemUpdate` | 200, no body | DB |

### 2.7 Operations

| API name | Method | Endpoint | Controller | Purpose | Auth | Authorization |
|---|---|---|---|---|---|---|
| Health and info | GET | `/actuator/health/**`, `/actuator/info` | Spring Boot Actuator (`SecurityConfig`) | Probes, build info | No | Public |
| Metrics | GET | `/actuator/prometheus` | Actuator | Prometheus scrape | Yes | Authority `ROLE_CAN_ADMIN` |

Only `health`, `info` and `prometheus` are exposed (`management.endpoints.web.exposure.include`). Every other path is denied by `anyRequest().denyAll()`. In the compose stack nginx proxies only `/api/`, so `/actuator/**` is reachable only inside the Docker network.

**Count:** 18 controller endpoints + 2 actuator route groups = 20 inventory rows (cross-checked against the controller sources in §21).

### 2.8 Background jobs (no HTTP interface)

| Job | Schedule | Class → method | Purpose |
|---|---|---|---|
| Outbox dispatcher | every 5 s (`cancellation.outbox.poll-millis`) | `Schedulers.deliverOutbox` → `OutboxServiceImpl.deliverBatch` | Delivers ID-system hooks and notifications |
| Timer sweep | cron `0 */5 * * * *` (`cancellation.timers.cron`) | `Schedulers.fireTimers` → `TimerServiceImpl.fireDueTimers` | Runs system actions for expired stage timers; keeps event partitions 12 months ahead |

---

## 3. Detailed API Specification

### 3.0 Conventions common to every `/api/**` endpoint

**Request headers**

| Header | Mandatory | Type | Example | Description |
|---|---|---|---|---|
| `Authorization` | Yes | `Bearer <JWT>` | `Bearer eyJ…` | Keycloak access token. Missing or invalid → 401 with empty body. |
| `Content-Type` | Yes when a body is sent | string | `application/json` | Other types → 415 `REQUEST_REJECTED`. Upload uses `multipart/form-data`. |
| `Accept` | No | string | `application/json` | Not enforced by the code. |
| `X-Correlation-Id` | No | string `[A-Za-z0-9-]{8,64}` | `3f1c9a52-…` | Echoed in the response, written to logs (`correlationId` MDC key) and to `cs_case_event.correlation_id`. If absent or malformed a UUID is generated. Implemented in `AppConfig.correlationFilter`. |
| `Idempotency-Key` | No | `[A-Za-z0-9-_]{8,100}` | `demo-key-1a2b3c4d5e` | Only on `POST /cases`. |
| Request ID, Tenant ID | — | — | — | **[not implemented]** No such headers exist. |

**Response headers** [observed]: `X-Correlation-Id`, `Content-Type`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` (from `SecurityConfig`). In the compose stack nginx adds `Content-Security-Policy` and `Permissions-Policy`.

**Error format.** Every error from the service is RFC 7807 `application/problem+json` with an extra `code` property and optional `details` array (§5). Exceptions: 401 responses from the resource server have an empty body and a `WWW-Authenticate` header.

**Unknown JSON properties.** `spring.jackson.deserialization.fail-on-unknown-properties: false`, so unknown fields in a request body are silently ignored at the top level. (Inside `ActionCommand.data`, unknown fields are rejected by the action field validation: `"<name>: not a field of this action"`.)

**Date/time.** Timestamps are ISO-8601 UTC (`OffsetDateTime`, `jdbc.time_zone: UTC`). Dates are `yyyy-MM-dd`.

---
### 3.1 `GET /api/v1/me` — Who am I

| Item | Value |
|---|---|
| Description | Returns the caller's id, display name and logical roles. The UI uses it to build the menu. |
| Controller → method | `web/CaseController.java` → `me(@CurrentActor Actor)` |
| Service | None. The `Actor` is built by `security/ActorResolver.current()`. |
| Authentication | Bearer JWT. |
| Authorization | Any user whose token maps to at least one role of the active workflow; otherwise 403 `FORBIDDEN` "No role in this application". |
| Idempotency | Read-only. |
| Path / query parameters | None. |
| Request body | None. |

**Response 200** `Me`

| Field | Type | Description |
|---|---|---|
| `id` | string | JWT `sub` claim. |
| `name` | string | JWT `name` claim, else `preferred_username`, else `sub`. |
| `roles` | string[] | Logical roles, sorted (e.g. `LEGAL_OFFICER`). Derived from the token's `realm_access.roles` through each role's `keycloakRole` in the active workflow. |

[observed] as user `submitter`:
```json
{"id":"00000000-0000-4000-8000-000000000001","name":"Sam Submitter","roles":["STOPLIST_SUBMITTER"]}
```

**Errors:** 401 (no/invalid token), 403 `FORBIDDEN` (no mapped role). Database: none beyond the cached workflow definition.

---

### 3.2 `POST /api/v1/cases` — Submit a stop-listing

| Item | Value |
|---|---|
| Description | Creates a case, validates the request, checks mandatory documents, assigns a Legal Officer round-robin, logs a `SUBMIT` event, queues the ID-system hook and notification, then runs the workflow's auto action (`REVIEW`) which moves the case to `UNDER_REVIEW`. |
| Controller → method | `CaseController.create` |
| Service | `service/impl/CaseServiceImpl.create` (`@Transactional`) |
| Authentication | Bearer JWT. |
| Authorization | Caller must hold a role listed in the workflow `intake.roles` (v1: `STOPLIST_SUBMITTER`, `LEGAL_OFFICER`), else 403. |
| Idempotency | Header `Idempotency-Key` (optional). Same key + same reporter returns the original outcome, status 201 again [observed]; same key from another user → 409 `IDEMPOTENCY_KEY_USED`. The replay does **not** re-validate the new body. Backed by unique index `uq_cs_case_idem`. |

**Headers:** common (§3.0) plus `Idempotency-Key` (`[A-Za-z0-9\-_]{8,100}`, else 422 `VALIDATION`). **Path/query parameters:** none.

**Request body** `CreateCaseRequest` (`dto/Dtos.java`)

| Field | Type | Mandatory | Constraints (as implemented) | Example | Description |
|---|---|---|---|---|---|
| `idType` | string | Yes | Trimmed, upper-cased; must be `NIN` or `AIN`. | `NIN` | Identifier type. |
| `idValue` | string | Yes | Trimmed, upper-cased; 1–50 characters. | `CM8B075D2451A0` | The NIN or AIN. |
| `dateOfBirth` | date `yyyy-MM-dd` | Only if reference setting `DOB_MANDATORY` is `true` (seed: `false`) | If given and the register's date differs and `DOB_MISMATCH_BLOCKS` is `true` (seed: `true`) → 422 `DOB_MISMATCH`. With the stub identity lookup the register date is unknown, so no mismatch can occur in this build. | `1990-05-17` | Applicant date of birth. |
| `reasonCode` | string | Yes | Must be an active `STOPLIST_REASON` reference value. | `FRAUD` | Reason. |
| `reasonComment` | string | When `reasonCode` is `OTHER` | Non-blank when `OTHER` (also enforced by DB check `ck_cs_case_other_reason`); at most 4000 characters. | | Free text. |
| `requestingEntity` | string | Yes | Active `REQUESTING_ENTITY` value. | `CMI` | Who asked. |
| `requestingEntityOther` | string | When `requestingEntity` is `OTHER` | Non-null (DB check `ck_cs_case_other_entity`); the service requires non-blank; at most 200 characters. | | Name of the other entity. |
| `contactEmail` | string | No | **No format check**, only length ≤ 254 (`varchar(254)`). Before commit `fedebbc` an over-long value reached the database and returned a misleading 409 `CONFLICT`. | `applicant@example.org` | Notification address. |
| `contactCountryCode` | string | No | Length ≤ 10 only. | `+256` | |
| `contactPhone` | string | No | Length ≤ 30 only. | `700000000` | |
| `documentIds` | UUID[] | Effectively yes | Ids returned by `POST /documents`. The set of uploaded `docType`s must cover every mandatory `SUBMISSION\|…` document for the `idType` (seed: `SUBMISSION\|COMPLAINT___REFERRAL_LETTER`, `SUBMISSION\|SUPPORTING_EVIDENCE`). Each must be `STAGED`; a document can be linked to only one case. | | Supporting documents. |
| `termsAccepted` | boolean | Yes | Must be `true`. The value itself is not stored; the current `TNC_VERSION` setting is stored in `cs_case.attrs.tncVersion`. | `true` | Terms and conditions accepted. |

**Validation order** (`CaseServiceImpl.create`): role → `Idempotency-Key` format → idempotent replay lookup → field validation (all field errors are collected and returned together) → identity lookup (`ID_NOT_FOUND`) → date-of-birth mismatch → mandatory documents → case insert (`saveAndFlush`: unique index `uq_cs_case_open_id` may reject a second open case) → document attach (`DOCUMENT_NOT_AVAILABLE`) → event, outbox → auto action. A consequence you can see in the examples: missing-document errors are reported *before* the duplicate-open-case error.

**Business rule:** only one open case per NIN/AIN (`uq_cs_case_open_id` on `(id_type, id_value) WHERE closed_at IS NULL`).

**Response 201** `CaseOutcome`: `applicationId` (format `<APPLICATION_ID_PREFIX>-<yyyy>-<9-digit sequence>`, from SQL function `cs_next_application_id()`), `status`, `version`.

**Errors:** 403 `FORBIDDEN`; 422 `VALIDATION` (with `details[]`), `ID_NOT_FOUND`, `DOB_MISMATCH`, `DOCUMENTS_REQUIRED` (`details[]` lists missing `STAGE|CATEGORY`), `DOCUMENT_NOT_AVAILABLE`; 409 `IDEMPOTENCY_KEY_USED`, `ALREADY_OPEN`, `CONFLICT`, `NO_ASSIGNEE_AVAILABLE`; 503 `NO_ACTIVE_WORKFLOW`.

**Valid request and response** [observed]

```bash
curl -i -X POST http://localhost:4200/api/v1/cases -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: demo-key-6939009075" -H 'Content-Type: application/json' -d '{"idType": "NIN", "idValue": "CM8B075D2451A0", "dateOfBirth": "1990-05-17", "reasonCode": "FRAUD", "requestingEntity": "CMI", "contactEmail": "applicant@example.org", "contactCountryCode": "+256", "contactPhone": "700000000", "documentIds": ["d3ebdb51-84b9-4d1e-acc1-ab17ed46e7aa", "e49b7064-e24e-4801-ad2d-be9a7dff8a54"], "termsAccepted": true}'
```

```http
HTTP/1.1 201 
Content-Type: application/json
X-Correlation-Id: 1ac3e76c-7fed-4ae9-8796-6d172270d4b5

{
  "applicationId": "CSP-2026-000000003",
  "status": "UNDER_REVIEW",
  "version": 1
}
```

**Replay with the same `Idempotency-Key`** [observed]

```bash
curl -i -X POST http://localhost:4200/api/v1/cases -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: demo-key-6939009075" -H 'Content-Type: application/json' -d '{"idType": "NIN", "idValue": "CM8B075D2451A0", "dateOfBirth": "1990-05-17", "reasonCode": "FRAUD", "requestingEntity": "CMI", "contactEmail": "applicant@example.org", "contactCountryCode": "+256", "contactPhone": "700000000", "documentIds": ["d3ebdb51-84b9-4d1e-acc1-ab17ed46e7aa", "e49b7064-e24e-4801-ad2d-be9a7dff8a54"], "termsAccepted": true}'
```

```http
HTTP/1.1 201 
Content-Type: application/json
X-Correlation-Id: 2450fcdc-ce2e-49a9-99da-b44f2b5f4342

{
  "applicationId": "CSP-2026-000000003",
  "status": "UNDER_REVIEW",
  "version": 1
}
```

**Second open case for the same NIN** (with fresh documents) [observed]

```bash
curl -i -X POST http://localhost:4200/api/v1/cases -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: other-9fcc154033" -H 'Content-Type: application/json' -d '{"idType": "NIN", "idValue": "CM8B075D2451A0", "dateOfBirth": "1990-05-17", "reasonCode": "FRAUD", "requestingEntity": "CMI", "contactEmail": "applicant@example.org", "contactCountryCode": "+256", "contactPhone": "700000000", "documentIds": ["aac02e98-4a43-41af-89f6-0de839d0d742", "157cd902-37fb-47a8-8e78-172f0e59795b"], "termsAccepted": true}'
```

```http
HTTP/1.1 409 
Content-Type: application/problem+json
X-Correlation-Id: 3c3d3a26-0de4-4229-a617-27dcb553aba8

{
  "detail": "An open case already exists for this NIN/AIN",
  "status": 409,
  "title": "Conflict",
  "code": "ALREADY_OPEN"
}
```

**Field validation errors** [observed]

```bash
curl -i -X POST http://localhost:4200/api/v1/cases -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"idType": "XYZ", "idValue": "", "reasonCode": "NOPE", "requestingEntity": "OTHER", "termsAccepted": false}'
```

```http
HTTP/1.1 422 
Content-Type: application/problem+json
X-Correlation-Id: 7734167f-62f5-4f2b-8cb6-08661b3f9961

{
  "detail": "Please correct the highlighted fields",
  "status": 422,
  "title": "VALIDATION",
  "code": "VALIDATION",
  "details": [
    "idType: must be NIN or AIN",
    "idValue: required, up to 50 characters",
    "reasonCode: not a valid reason",
    "requestingEntityOther: required when entity is Other",
    "termsAccepted: the terms and conditions must be accepted"
  ]
}
```

**Mandatory documents missing** [observed]

```bash
curl -i -X POST http://localhost:4200/api/v1/cases -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"idType": "NIN", "idValue": "CM02FC9BFCFAFE", "dateOfBirth": "1990-05-17", "reasonCode": "FRAUD", "requestingEntity": "CMI", "contactEmail": "applicant@example.org", "contactCountryCode": "+256", "contactPhone": "700000000", "documentIds": [], "termsAccepted": true}'
```

```http
HTTP/1.1 422 
Content-Type: application/problem+json
X-Correlation-Id: 20a857c8-0905-472b-ae6b-caabec2031ea

{
  "detail": "Mandatory documents are missing",
  "status": 422,
  "title": "DOCUMENTS_REQUIRED",
  "code": "DOCUMENTS_REQUIRED",
  "details": [
    "SUBMISSION|COMPLAINT___REFERRAL_LETTER",
    "SUBMISSION|SUPPORTING_EVIDENCE"
  ]
}
```

**No token** and **role without intake permission** [observed]

```bash
curl -i -X POST http://localhost:4200/api/v1/cases -H 'Content-Type: application/json' -d '{"idType": "NIN", "idValue": "CM8B075D2451A0", "dateOfBirth": "1990-05-17", "reasonCode": "FRAUD", "requestingEntity": "CMI", "contactEmail": "applicant@example.org", "contactCountryCode": "+256", "contactPhone": "700000000", "documentIds": ["d3ebdb51-84b9-4d1e-acc1-ab17ed46e7aa", "e49b7064-e24e-4801-ad2d-be9a7dff8a54"], "termsAccepted": true}'
```

```http
HTTP/1.1 401 
X-Correlation-Id: 7e5e1438-b9d5-4d7a-a6c4-c747c95fe295
WWW-Authenticate: Bearer resource_metadata="http://localhost/.well-known/oauth-protected-resource"


```

```bash
curl -i -X POST http://localhost:4200/api/v1/cases -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"idType": "NIN", "idValue": "CM37D8DC2E3319", "dateOfBirth": "1990-05-17", "reasonCode": "FRAUD", "requestingEntity": "CMI", "contactEmail": "applicant@example.org", "contactCountryCode": "+256", "contactPhone": "700000000", "documentIds": ["d3ebdb51-84b9-4d1e-acc1-ab17ed46e7aa", "e49b7064-e24e-4801-ad2d-be9a7dff8a54"], "termsAccepted": true}'
```

```http
HTTP/1.1 403 
Content-Type: application/problem+json
X-Correlation-Id: e281b836-9041-4740-896e-44488007380a

{
  "detail": "Your role cannot submit a stop-listing",
  "status": 403,
  "title": "FORBIDDEN",
  "code": "FORBIDDEN"
}
```


---

### 3.3 `GET /api/v1/cases?q=` — Search cases

| Item | Value |
|---|---|
| Description | Finds cases whose application id or NIN/AIN value equals `q` (case-insensitive). Up to 50 results, newest first. Cases the caller may not view are filtered out silently. |
| Controller → method | `CaseController.search` |
| Service | `CaseServiceImpl.search` → `CaseRepository.findByApplicationIdOrIdValue` |
| Authorization | Visibility rule `CaseAccessPolicyImpl.canView` (§11.4). |
| Idempotency | Read-only. |

| Query parameter | Type | Mandatory | Default | Validation | Description |
|---|---|---|---|---|---|
| `q` | string | Yes | — | Missing → 400 `REQUEST_REJECTED`. Blank → empty list. Trimmed and upper-cased. | Exact application id or id value. No partial or wildcard search. |

**Response 200** `List<CaseListItem>`: `applicationId`, `idType`, `idValueMasked` (all but the last 4 characters replaced by `*`), `status`, `reasonCode`, `assignedToName`, `createdAt`, `stageDueAt`.

```bash
curl -i -X GET http://localhost:4200/api/v1/cases?q=CSP-2026-000000003 -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 200 
Content-Type: application/json
X-Correlation-Id: 53623c03-8d59-4c26-9d42-a941e12f2d9b

[
  {
    "applicationId": "CSP-2026-000000003",
    "idType": "NIN",
    "idValueMasked": "**********51A0",
    "status": "UNDER_REVIEW",
    "reasonCode": "FRAUD",
    "assignedToName": "Lena Legal-One",
    "createdAt": "2026-12-15T00:48:37.546213Z",
    "stageDueAt": null
  }
]
```


---

### 3.4 `GET /api/v1/cases/{applicationId}` — Case detail

| Item | Value |
|---|---|
| Description | Complete case file: header, status label, all stage records, full event history, attached documents and the actions available to the caller. |
| Controller → method | `CaseController.detail` |
| Service | `CaseServiceImpl.detail` (`@Transactional(readOnly=true)`), `ActionServiceImpl.availableActions` |
| Authorization | `CaseAccessPolicy.requireView`; a case the caller may not see returns **404**, not 403, so existence is not revealed. |
| Idempotency | Read-only. |

| Path parameter | Type | Mandatory | Validation | Description |
|---|---|---|---|---|
| `applicationId` | string | Yes | Exact match, case-sensitive. No format check. | e.g. `CSP-2026-000000003` |

**Response 200** `CaseDetail`

| Field | Type | Description |
|---|---|---|
| `header` | `CaseHeader` | `applicationId, idType, idValue` (full value, not masked), `dateOfBirth, status, workflowVersion, reasonCode, reasonComment, requestingEntity, requestingEntityOther, reporterName, assignedToId, assignedToName, assignedToRole, stageDueAt, closedAt, version, createdAt` |
| `statusLabel` | string | Label from the workflow version stored on the case. |
| `stages` | `StageView[]` | `seq, stageCode, state (OPEN/CLOSED), assignedToName, assignedToRole, unitCode, openedAt, dueAt, extendedCount, outcome, comments, closedAt, data{}` |
| `events` | `EventView[]` | `eventSeq, action, fromStatus, toStatus, actorName, actorRole, comment, details{}, at` |
| `documents` | `DocView[]` | `id, docType, fileName, sizeBytes, stageSeq, uploadedAt` (attached documents only) |
| `actions` | `ActionOption[]` | `code, label, enabled, reason (why disabled), fields[], commentRequired, requiredDocuments[]` |

`header.version` is the value to send as `expectedVersion` in §3.5. Example (arrays shortened to two items) [observed]:

```bash
curl -i -X GET http://localhost:4200/api/v1/cases/CSP-2026-000000003 -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 200 
Content-Type: application/json
X-Correlation-Id: 95491c00-e07d-40ba-ae7a-b54e69676eed

{
  "header": {
    "applicationId": "CSP-2026-000000003",
    "idType": "NIN",
    "idValue": "CM8B075D2451A0",
    "dateOfBirth": "1990-05-17",
    "status": "UNDER_REVIEW",
    "workflowVersion": 1,
    "reasonCode": "FRAUD",
    "reasonComment": null,
    "requestingEntity": "CMI",
    "requestingEntityOther": null,
    "reporterName": "Sam Submitter",
    "assignedToId": "00000000-0000-4000-8000-000000000002",
    "assignedToName": "Lena Legal-One",
    "assignedToRole": "LEGAL_OFFICER",
    "stageDueAt": null,
    "closedAt": null,
    "version": 1,
    "createdAt": "2026-12-15T00:48:37.546213Z"
  },
  "statusLabel": "Under Review",
  "stages": [],
  "events": [
    {
      "eventSeq": 1,
      "action": "SUBMIT",
      "fromStatus": null,
      "toStatus": "STOP_LISTED",
      "actorName": "Sam Submitter",
      "actorRole": "STOPLIST_SUBMITTER",
      "comment": null,
      "details": {
        "reasonCode": "FRAUD",
        "requestingEntity": "CMI"
      },
      "at": "2026-12-15T00:48:37.546213Z"
    },
    {
      "eventSeq": 2,
      "action": "REVIEW",
      "fromStatus": "STOP_LISTED",
      "toStatus": "UNDER_REVIEW",
      "actorName": "System",
      "actorRole": "SYSTEM",
      "comment": null,
      "details": {},
      "at": "2026-12-15T00:48:37.558604Z"
    }
  ],
  "documents": [
    {
      "id": "d3ebdb51-84b9-4d1e-acc1-ab17ed46e7aa",
      "docType": "SUBMISSION|COMPLAINT___REFERRAL_LETTER",
      "fileName": "sample.pdf",
      "sizeBytes": 45,
      "stageSeq": 1,
      "uploadedAt": "2026-12-15T00:48:37.512655Z"
    },
    {
      "id": "e49b7064-e24e-4801-ad2d-be9a7dff8a54",
      "docType": "SUBMISSION|SUPPORTING_EVIDENCE",
      "fileName": "sample.pdf",
      "sizeBytes": 45,
      "stageSeq": 1,
      "uploadedAt": "2026-12-15T00:48:37.528324Z"
    }
  ],
  "actions": [
    {
      "code": "ISSUE_NOTICE",
      "label": "Issue Notice of Intention to Cancel",
      "enabled": true,
      "reason": null,
      "fields": [
        {
          "name": "comment",
          "label": "Comments",
          "type": "longtext",
          "required": false,
          "refType": null,
          "maxLength": null,
          "requiredWhen": null,
          "bind": null
        }
      ],
      "commentRequired": false,
      "requiredDocuments": []
    },
    {
      "code": "FLAG_INTERVIEW",
      "label": "Flag for Interview",
      "enabled": true,
      "reason": null,
      "fields": [
        {
          "name": "interviewReason",
          "label": "Reason for interview",
          "type": "ref",
          "required": true,
          "refType": "INTERVIEW_REASON",
          "maxLength": null,
          "requiredWhen": null,
          "bind": null
        },
        {
          "name": "interviewDate",
          "label": "Interview date",
          "type": "date",
          "required": false,
          "refType": null,
          "maxLength": null,
          "requiredWhen": null,
          "bind": null
        }
      ],
... (shortened)
```

A different `LEGAL_OFFICER` who is not assigned can also open the case, because the role has `searchAll: true`. The reporting user can open it too. [observed]


---

### 3.5 `POST /api/v1/cases/{applicationId}/actions` — Perform a workflow action

| Item | Value |
|---|---|
| Description | Executes one configured action (e.g. `ISSUE_NOTICE`, `FLAG_INTERVIEW`, `CANCEL_RECORD`). Everything happens in one transaction under a row lock on the case. |
| Controller → method | `CaseController.act` (`@Valid @RequestBody ActionCommand`) |
| Service | `CaseServiceImpl.act` → `ActionServiceImpl.execute(caseId, action, expectedVersion, actor, input)` → `apply` |
| Authorization | Role must be in the action's `roles`; unless the action sets `assignedOnly:false`, the case must be assigned to the caller (`SYSTEM_ADMIN` bypasses assignment); case must be visible (404 otherwise). |
| Idempotency | **None.** Repeating a successful action either fails (`NOT_ALLOWED_IN_STATUS`, because the status changed) or, for actions whose target is the same status, may run again. Use `expectedVersion` for safe retries: a second attempt with the old version returns 409 `STALE_VERSION`. |
| Concurrency | `CaseRepository.lockById` (`PESSIMISTIC_WRITE`, i.e. `SELECT … FOR UPDATE`), then the `expectedVersion` comparison, plus JPA `@Version` on `cs_case.version`. |

| Path parameter | Type | Mandatory | Description |
|---|---|---|---|
| `applicationId` | string | Yes | Case application id. |

**Request body** `ActionCommand`

| Field | Type | Mandatory | Constraints | Description |
|---|---|---|---|---|
| `action` | string | Yes | `@NotBlank` → 400 `VALIDATION` if missing/blank. Must be a non-system action of the case's workflow version. | Action code (see the catalog, §6.4). |
| `expectedVersion` | long | No (recommended) | If present must equal the case's current `version`, else 409 `STALE_VERSION`. | Optimistic check. |
| `comment` | string | Per action | Required when the action has `commentRequired` or a required `comment` field. May alternatively be sent as `data.comment`. | Stored on the event and the stage. |
| `data` | object | Per action | Keys must be exactly the action's `fields`; types and rules below. | Action form fields. |
| `documentIds` | UUID[] | Per action | Staged documents to attach; required categories checked (`documentStage`, `documentWhen`). | |

**Field validation (`ActionServiceImpl.validateFields`)** — messages are returned as `details[]` of a 422 `VALIDATION`:

| Field `type` | Rule | Message |
|---|---|---|
| any | required (or `requiredWhen`) and blank | `<name>: required` |
| `boolean` | must be JSON `true`/`false` | `<name>: must be true or false` |
| `date` | `yyyy-MM-dd` | `<name>: must be a date (yyyy-MM-dd)` |
| `number` | JSON number | `<name>: must be a number` |
| `ref` | active value of `refType` | `<name>: '<v>' is not a valid <refType>` |
| `text`/`longtext` | string, `maxLength` if set, never over 4000 | `<name>: must be text` / `longer than <n>` / `too long` |
| unknown key | not in the action's fields | `<key>: not a field of this action` |

**Order of checks** (`ActionServiceImpl.execute` / `apply`): lock case → `expectedVersion` → action exists (`UNKNOWN_ACTION`) → action is not a system action (`FORBIDDEN`) → case not closed (`CASE_CLOSED`) → status allows the action (`NOT_ALLOWED_IN_STATUS`) → role (`FORBIDDEN`) → assignment (`FORBIDDEN`) → field validation (`VALIDATION`) → comment (`COMMENT_REQUIRED`) → guards (`GUARD_FAILED`) → documents (`DOCUMENTS_REQUIRED`) → assignment resolution (`NO_OWNER`, `NO_ASSIGNEE_AVAILABLE`, `UNKNOWN_USER`) → stage changes (`NO_OPEN_STAGE`, `EXTENSION_EXHAUSTED`) → case update, event, outbox.

**Response 200** `CaseOutcome { applicationId, status, version }`.

Successful `ISSUE_NOTICE` [observed]:

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003/actions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"action": "ISSUE_NOTICE", "expectedVersion": 1, "comment": "Notice of intention to cancel issued"}'
```

```http
HTTP/1.1 200 
Content-Type: application/json
X-Correlation-Id: 156ee7e1-bded-4a91-a820-0ccf5034fc72

{
  "applicationId": "CSP-2026-000000003",
  "status": "NOTICE_ISSUED",
  "version": 2
}
```

Stale version, unknown action, wrong status, not assigned, wrong role [observed]:

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003/actions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"action": "ISSUE_NOTICE", "expectedVersion": 6}'
```

```http
HTTP/1.1 409 
Content-Type: application/problem+json
X-Correlation-Id: 602c6fb9-1d2a-446e-98b4-ec921d8c88d4

{
  "detail": "The case was changed by someone else; reload and retry",
  "status": 409,
  "title": "STALE_VERSION",
  "code": "STALE_VERSION"
}
```

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003/actions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"action": "DANCE", "expectedVersion": 1}'
```

```http
HTTP/1.1 422 
Content-Type: application/problem+json
X-Correlation-Id: 5993a71a-ee28-496c-9bd5-d24c70c25d56

{
  "detail": "Unknown action DANCE",
  "status": 422,
  "title": "UNKNOWN_ACTION",
  "code": "UNKNOWN_ACTION"
}
```

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003/actions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"action": "CANCEL_RECORD", "expectedVersion": 1}'
```

```http
HTTP/1.1 409 
Content-Type: application/problem+json
X-Correlation-Id: 933a044f-be26-4fd1-b316-c9bd1ed153b0

{
  "detail": "Action CANCEL_RECORD is not available in status UNDER_REVIEW",
  "status": 409,
  "title": "NOT_ALLOWED_IN_STATUS",
  "code": "NOT_ALLOWED_IN_STATUS"
}
```

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003/actions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"action": "ISSUE_NOTICE", "expectedVersion": 1}'
```

```http
HTTP/1.1 403 
Content-Type: application/problem+json
X-Correlation-Id: c328f6cd-dcda-40e2-bccc-3d5d2001b80d

{
  "detail": "The case is not assigned to you",
  "status": 403,
  "title": "FORBIDDEN",
  "code": "FORBIDDEN"
}
```

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003/actions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"action": "ISSUE_NOTICE", "expectedVersion": 1}'
```

```http
HTTP/1.1 403 
Content-Type: application/problem+json
X-Correlation-Id: c0ecae78-403f-4665-8006-bef207a8d68b

{
  "detail": "Your role cannot perform ISSUE_NOTICE",
  "status": 403,
  "title": "FORBIDDEN",
  "code": "FORBIDDEN"
}
```

Missing `action` (bean validation) and malformed JSON [observed]:

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003/actions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"expectedVersion": 1}'
```

```http
HTTP/1.1 400 
Content-Type: application/problem+json
X-Correlation-Id: 43a4078f-357e-4973-8a7c-454332db5fcd

{
  "detail": "Request validation failed",
  "status": 400,
  "title": "Bad Request",
  "code": "VALIDATION",
  "details": [
    "action: must not be blank"
  ]
}
```

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003/actions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{bad'
```

```http
HTTP/1.1 400 
Content-Type: application/problem+json
X-Correlation-Id: cb7c88ba-21d9-4945-9bc1-88cb6db878c1

{
  "detail": "The request could not be processed",
  "status": 400,
  "title": "Bad Request",
  "code": "REQUEST_REJECTED"
}
```


---

### 3.6 `GET /api/v1/queues` — My queues

| Item | Value |
|---|---|
| Description | Queues (defined in the workflow) whose `roles` include one of the caller's roles, each with a live count. |
| Controller → method | `CaseController.queues` → `QueueServiceImpl.queues` |
| Idempotency | Read-only. |
| Parameters | None. |

**Response 200** `List<QueueSummary { code, label, count }>`. The count is computed by `CaseRepository.count(Specification)` per queue (one count query per queue per call).

```bash
curl -i -X GET http://localhost:4200/api/v1/queues -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 200 
Content-Type: application/json
X-Correlation-Id: f194e3ba-dc8e-47d9-bb55-e305200c24fe

[
  {
    "code": "REVIEW",
    "label": "Applications for Review",
    "count": 1
  },
  {
    "code": "INTERVIEW",
    "label": "Flagged for Interview",
    "count": 0
  },
  {
    "code": "NOTICE",
    "label": "Notice Sent to Cancel",
    "count": 0
  },
  {
    "code": "DISTRICT_REFERRED",
    "label": "My district referrals",
    "count": 0
  },
  {
    "code": "REVERSAL_ELIGIBLE",
    "label": "Cancelled records (reversal)",
    "count": 1
  },
  {
    "code": "REVERSAL_TRACK",
    "label": "Reversal tracking",
    "count": 0
  },
  {
    "code": "SUBMITTED",
    "label": "My submissions",
    "count": 0
  }
]
```


---

### 3.7 `GET /api/v1/queues/{code}/cases` — Queue contents

| Item | Value |
|---|---|
| Controller → method | `CaseController.queue` → `QueueServiceImpl.cases` |
| Authorization | Caller's role must be in the queue's `roles`, else 404 `NOT_FOUND` "Queue not found". |

| Parameter | In | Type | Mandatory | Default | Validation | Description |
|---|---|---|---|---|---|---|
| `code` | path | string | Yes | — | Must exist in the active workflow. | Queue code (e.g. `REVIEW`). |
| `page` | query | int | No | `0` | Negative values are treated as 0. Non-numeric → 400 `REQUEST_REJECTED`. | Zero-based page. |
| `size` | query | int | No | `20` | Clamped to 1–100. | Page size. |

Filter: `status IN queue.statuses` and, by queue `scope`: `ASSIGNED` → `assigned_to_id = caller`; `OWNED` → `owner_id = caller`; `REPORTER` → `reporter_id = caller`; `ALL` → no extra filter. Sort: `createdAt` descending (not configurable).

**Response 200** `PageDto<CaseListItem> { items[], total, page, size }`.

```bash
curl -i -X GET http://localhost:4200/api/v1/queues/REVIEW/cases?page=0&size=5 -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 200 
Content-Type: application/json
X-Correlation-Id: 7054a547-ab8c-4090-94e8-19ddf2d18624

{
  "items": [
    {
      "applicationId": "CSP-2026-000000003",
      "idType": "NIN",
      "idValueMasked": "**********51A0",
      "status": "UNDER_REVIEW",
      "reasonCode": "FRAUD",
      "assignedToName": "Lena Legal-One",
      "createdAt": "2026-12-15T00:48:37.546213Z",
      "stageDueAt": null
    }
  ],
  "total": 1,
  "page": 0,
  "size": 5
}
```


---

### 3.8 `POST /api/v1/documents` — Upload a document

| Item | Value |
|---|---|
| Description | Stores one file and records its metadata with state `STAGED`. The file becomes part of a case when its id is passed in `documentIds` of a create or action call. |
| Controller → method | `DocumentController.upload` → `DocumentServiceImpl.upload` (`@Transactional`) |
| Authorization | Any authenticated user with an application role. |
| Idempotency | None. Uploading the same file twice creates two documents. |

**Request** `multipart/form-data`

| Part | Type | Mandatory | Validation |
|---|---|---|---|
| `file` | file | Yes | Size > 0; ≤ `UPLOAD_MAX_MB` (seed 10) MB → else 422 `FILE_TOO_LARGE`; extension in `UPLOAD_ALLOWED_TYPES` (seed `pdf,jpg,png`; `jpeg` is treated as `jpg`) and the first bytes must match the type (`%PDF`, PNG signature, JPEG `FFD8`) → else 422 `FILE_TYPE`. Server limit 12 MB (`spring.servlet.multipart`); nginx also limits to 12 MB. |
| `docType` | string | Yes | Must be an active `DOC_REQUIREMENT` code in the form `STAGE\|CATEGORY`, e.g. `SUBMISSION\|SUPPORTING_EVIDENCE`; else 422 `VALIDATION`. |

The file name is sanitised (characters outside `A-Za-z0-9._- ` become `_`, max 200 characters from the end). Content is streamed to the object store under key `<first 2 chars of id>/<id>` while a SHA-256 is computed; the checksum is stored in `cs_document.checksum_sha256`. **`UPLOAD_MAX_FILES` exists in reference data but no code reads it** — the number of files per case is not limited by the code.

**Response 200** `UploadResult { id, docType, fileName, sizeBytes }` (note: 200, not 201).

```bash
curl -i -X POST http://localhost:4200/api/v1/documents -H "Authorization: Bearer $TOKEN" -F 'docType=SUBMISSION|COMPLAINT___REFERRAL_LETTER' -F 'file=@sample.pdf;type=application/pdf'
```

```http
HTTP/1.1 200 
Content-Type: application/json
X-Correlation-Id: aca384cc-7da0-4550-8245-feab3df0f05b

{
  "id": "d3ebdb51-84b9-4d1e-acc1-ab17ed46e7aa",
  "docType": "SUBMISSION|COMPLAINT___REFERRAL_LETTER",
  "fileName": "sample.pdf",
  "sizeBytes": 45
}
```

Wrong file content [observed]:

```bash
curl -i -X POST http://localhost:4200/api/v1/documents -H "Authorization: Bearer $TOKEN" -F 'docType=SUBMISSION|SUPPORTING_EVIDENCE' -F 'file=@fake.pdf'
```

```http
HTTP/1.1 422 
Content-Type: application/problem+json
X-Correlation-Id: 701e47f4-e3c3-4d8b-94d5-c41540bf1ecc

{
  "detail": "The file content does not match its type",
  "status": 422,
  "title": "FILE_TYPE",
  "code": "FILE_TYPE"
}
```


---

### 3.9 `GET /api/v1/documents/{id}/content` — Download a document

| Item | Value |
|---|---|
| Controller → method | `DocumentController.download` → `DocumentServiceImpl.download` |
| Authorization | Staged document (no case yet): only its uploader. Attached document: anyone who may view the case. Everything else → 404 `NOT_FOUND`. Deleted documents → 404. |

| Path parameter | Type | Validation |
|---|---|---|
| `id` | UUID | Not a UUID → 400 `REQUEST_REJECTED` [observed after the fix in commit `db6d1bf`; before it returned 500]. |

**Response 200:** file stream; `Content-Type` = stored type; `Content-Disposition` carries the stored file name (set by the controller; see the example).

```bash
curl -i -X GET http://localhost:4200/api/v1/documents/d3ebdb51-84b9-4d1e-acc1-ab17ed46e7aa/content -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 200 
Content-Type: application/pdf
X-Correlation-Id: 3310e6aa-e50d-425b-b6f3-3fcb8ec4cb3d
Content-Disposition: attachment; filename="sample.pdf"

%PDF-1.4
1 0 obj<<>>endobj
trailer<<>>
%%EOF

```


---

### 3.10 `GET /api/v1/reports/guest-token` — Superset guest token

| Item | Value |
|---|---|
| Controller → method | `ReportController.guestToken` → `ReportServiceImpl.guestToken` |
| Authorization | `LEGAL_SUPERVISOR`, `EXECUTIVE_DIRECTOR`, `SYSTEM_ADMIN`, `AUDITOR` (hard-coded set in `ReportServiceImpl.ALLOWED_ROLES`). |
| Query | `dashboard` (required): must be in `cancellation.reports.dashboards` (env `SUPERSET_DASHBOARDS`). |
| Behaviour | Logs in to Superset (`POST {supersetUrl}/api/v1/security/login`) with the service account, then requests a guest token (`POST …/api/v1/security/guest_token/`) restricted to that dashboard. `rls` is empty, so every allowed role sees all cases. |
| Response | `GuestToken { token }` |
| Errors | 403 role; 503 `REPORTS_DISABLED` (no `supersetUrl`); 404 `NOT_FOUND` (dashboard not configured); an error from Superset surfaces as 500 `INTERNAL` (no explicit handling, no timeout configured). |

**[not verified]** No dashboard has been authored and no guest token has been issued against a real Superset. Examples [observed]:

```bash
curl -i -X GET http://localhost:4200/api/v1/reports/guest-token?dashboard=overview -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 403 
Content-Type: application/problem+json
X-Correlation-Id: 5448506f-0e39-423b-ac99-d4efbed0ad0d

{
  "detail": "Your role cannot view reports",
  "status": 403,
  "title": "FORBIDDEN",
  "code": "FORBIDDEN"
}
```

```bash
curl -i -X GET http://localhost:4200/api/v1/reports/guest-token?dashboard=overview -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 404 
Content-Type: application/problem+json
X-Correlation-Id: d04d0263-556c-4de2-8679-2ca7d7246811

{
  "detail": "Dashboard not found",
  "status": 404,
  "title": "NOT_FOUND",
  "code": "NOT_FOUND"
}
```


---

### 3.11 `GET /api/v1/workflow` — Active workflow

Returns the active `WorkflowDef` (model in §4.3) so the UI can render labels, queues and action forms. Controller `WorkflowController.activeWorkflow` → `WorkflowAdminServiceImpl.activeDefinition` → `WorkflowService.active()`. The active definition is cached in memory and re-read from `cs_workflow_config` at most every 5 seconds (`WorkflowServiceImpl.ACTIVE_TTL_MS`) and immediately after a publish on the same instance. With several service instances another instance can serve the previous version for up to 5 seconds after a publish. Errors: 503 `NO_ACTIVE_WORKFLOW` when no ACTIVE row exists.

### 3.12 `GET /api/v1/admin/workflow/versions` — List versions (`SYSTEM_ADMIN`)

`VersionInfo { version, state (DRAFT|ACTIVE|RETIRED), comment, createdBy, createdAt, activatedAt }` for every row of `cs_workflow_config`. Non-admin → 403 `FORBIDDEN` "Administrator role required".

```bash
curl -i -X GET http://localhost:4200/api/v1/admin/workflow/versions -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 200 
Content-Type: application/json
X-Correlation-Id: 33503a9e-6c1a-42ac-acd7-19cb2b7a6919

[
  {
    "version": 1,
    "state": "ACTIVE",
    "comment": "Initial definition from BRD v3.0",
    "createdBy": "system",
    "createdAt": "2026-12-04T20:44:48.420963Z",
    "activatedAt": "2026-12-04T20:44:48.420963Z"
  }
]
```

```bash
curl -i -X GET http://localhost:4200/api/v1/admin/workflow/versions -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 403 
Content-Type: application/problem+json
X-Correlation-Id: 36b9e6f1-9afd-4e40-8481-82ecb755a48b

{
  "detail": "Administrator role required",
  "status": 403,
  "title": "FORBIDDEN",
  "code": "FORBIDDEN"
}
```


### 3.13 `POST /api/v1/admin/workflow/validate` — Validate a definition (`SYSTEM_ADMIN`)

Body: a `WorkflowDef` (§4.3). Returns `{ errors[], warnings[] }`; the definition is valid when `errors` is empty. HTTP status is 200 whether or not the definition is valid. Rules checked by `WorkflowValidator.validate` include: duplicate status/stage/action codes; timer day counts and `onExpiry` actions (must exist and be system actions); intake `initialStatus` and `autoAction`; each action's `from`/`to` statuses, roles, stages, builtin, assignee rule, field types, reference types, guard types and guard stages; **statuses unreachable from the initial status; statuses with no outgoing action that are not marked terminal/final** (`WorkflowValidator.java` lines 107–124). It checks structure and references; it does not check whether the business rules are right. A notification event that has no template in `NOTIFICATION_TEMPLATE` is reported as a **warning** (commit `44583d2`; before it was an error that blocked saving a draft, and the seed has no template for `STOP_LIST_SUBMITTED` or `REVERSAL_SUBMITTED`, so no draft of the seeded workflow could be saved).

```bash
curl -i -X POST http://localhost:4200/api/v1/admin/workflow/validate -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"name": "x", "roles": {}, "statuses": [], "stages": [], "actions": [], "queues": [], "intake": {"roles": [], "initialStatus": "NOPE"}}'
```

```http
HTTP/1.1 200 
Content-Type: application/json
X-Correlation-Id: cf5e49bd-89d5-4764-887a-3671e31c7d28

{
  "errors": [
    "Intake initialStatus unknown: NOPE"
  ],
  "warnings": []
}
```


### 3.14 `POST /api/v1/admin/workflow/drafts` — Save a draft (`SYSTEM_ADMIN`)

Query `comment` (optional); body `WorkflowDef`. Validates first; errors → 422 `INVALID_WORKFLOW` with `details[]`. Otherwise inserts a new row with the next version number and state `DRAFT`. Response `DraftResult { version, warnings[] }`. A draft has no effect on running cases.

### 3.15 `POST /api/v1/admin/workflow/{version}/publish` — Publish (`SYSTEM_ADMIN`)

Path `version` (int; non-numeric → 400). Only a `DRAFT` can be published (409 `NOT_A_DRAFT`; unknown version → 404). Re-validates (422 `INVALID_WORKFLOW`). Sets the current ACTIVE row to `RETIRED`, flushes, sets the target to `ACTIVE` with `activated_at`, flushes, refreshes the in-memory cache. The partial unique index `uq_cs_workflow_one_active` guarantees a single ACTIVE row. Response `PublishResult { active, warnings[] }` where `active` is the new active version number. **There is no second-approver step and no dry run in this build.** Existing cases keep the version stored in `cs_case.workflow_version`; new cases and the queues/UI use the new active version. To roll back, copy an old version to a draft and publish it.

### 3.16 `POST /api/v1/admin/workflow/{version}/copy-to-draft` — Copy (`SYSTEM_ADMIN`)

Creates a new `DRAFT` with the definition of an existing version and comment `Copy of v<n>`. Response `DraftResult`. Unknown version → 404.

**Observed against the sandbox after commit `44583d2`** (the warnings list is shortened here; each entry is a message string):

```http
POST /api/v1/admin/workflow/drafts?comment=documentation%20example   -> 200  {"version":2,"warnings":["Intake: notification event STOP_LIST_SUBMITTED has no template, so no message will be sent", "..."]}
POST /api/v1/admin/workflow/2/publish                                  -> 200  {"active":2,"warnings":["..."]}
POST /api/v1/admin/workflow/2/publish                                  -> 409  {"code":"NOT_A_DRAFT", "detail":"Only a draft can be published; to roll back, publish a new draft copied from an older version", ...}
POST /api/v1/admin/workflow/2/copy-to-draft                            -> 200  {"version":3,"warnings":[]}
POST /api/v1/admin/workflow/999/publish                                -> 404  {"code":"NOT_FOUND","detail":"Version not found", ...}
```

Before that commit the first call returned 422 `INVALID_WORKFLOW` because the seeded workflow names two notification events (`STOP_LIST_SUBMITTED`, `REVERSAL_SUBMITTED`) that have no template.

### 3.17 `GET /api/v1/ref-data/{type}` — Reference values

Active values of one `type`, ordered by `sort_order` then label. `RefItem { code, label, active, sortOrder, meta{} }`. Any authenticated user. Types seen in the seed: `STOPLIST_REASON`, `REQUESTING_ENTITY`, `DOC_REQUIREMENT`, `SETTING`, plus types used by action fields (`INTERVIEW_REASON`, `UNIT`, `ESCALATION_REASON`, `ALIEN_CANCEL_REASON`, `CARD_SURRENDER`, `DEFECT_REASON`, `REJECTION_REASON`, `REVERSAL_REASON`) and notification templates. **Note:** the list is not restricted by role, so every signed-in user can read all `SETTING` values and templates.

### 3.18 `PUT /api/v1/admin/ref-data/{type}/{code}` — Upsert a reference value (`SYSTEM_ADMIN`)

Path: `type` must match `[A-Z_]{2,40}`, `code` must match `[A-Za-z0-9_|\-]{1,100}` (else 422 `VALIDATION`). Body `RefItemUpdate { label (required), active (default true), sortOrder (default 0), meta{} (default {}) }`. Creates or updates `cs_ref_data` and records `updated_at`, `updated_by`. Returns 200 with no body. Settings (e.g. `UPLOAD_MAX_MB`, `DOB_MANDATORY`, `TNC_VERSION`) take effect on the next read: reference data is **not** cached.

```bash
curl -i -X PUT http://localhost:4200/api/v1/admin/ref-data/SETTING/TNC_VERSION -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"label": "x"}'
```

```http
HTTP/1.1 403 
Content-Type: application/problem+json
X-Correlation-Id: c8de657e-fcc1-48ab-bc99-7290d6ed871e

{
  "detail": "Administrator role required",
  "status": 403,
  "title": "FORBIDDEN",
  "code": "FORBIDDEN"
}
```


### 3.19 `GET /actuator/health/**`, `/actuator/info` (public) and 3.20 `GET /actuator/prometheus`

Health shows no details (`management.endpoint.health.show-details: never`) and has liveness and readiness probes enabled (`/actuator/health/liveness`, `/actuator/health/readiness`); the compose healthcheck calls readiness. `/actuator/prometheus` requires authority `ROLE_CAN_ADMIN` (Keycloak role `CAN_ADMIN`). Metrics are listed in §16.2.

### 3.21 Responses for unmatched requests [observed]

```bash
curl -i -X POST http://localhost:4200/api/v1/cases/CSP-2026-000000003 -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 405 
Content-Type: application/problem+json
X-Correlation-Id: dbbff9d5-a280-4754-8fae-a9d429a2c8c5

{
  "detail": "The request could not be processed",
  "status": 405,
  "title": "Method Not Allowed",
  "code": "REQUEST_REJECTED"
}
```

```bash
curl -i -X GET http://localhost:4200/api/v1/nothing -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 404 
Content-Type: application/problem+json
X-Correlation-Id: 5082bc68-6585-4df6-a231-cbcca10806db

{
  "detail": "The request could not be processed",
  "status": 404,
  "title": "Not Found",
  "code": "REQUEST_REJECTED"
}
```

---

## 4. Request and Response Models

All DTOs are Java `record`s in `dto/Dtos.java` unless noted. JSON uses the record component names (camelCase). Dates are ISO-8601 (`yyyy-MM-dd`); timestamps are ISO-8601 instants in UTC. Fields marked "nullable" are serialised as `null` or omitted when empty (Jackson default for this service has not been changed, so treat both as possible).

### 4.1 Requests

| Model | Fields (type) | Used by |
|---|---|---|
| `CreateCaseRequest` | `idType` string, `idValue` string, `dateOfBirth` date, `reasonCode` string, `reasonComment` string, `requestingEntity` string, `requestingEntityOther` string, `contactEmail` string, `contactCountryCode` string, `contactPhone` string, `documentIds` UUID[], `termsAccepted` boolean | §3.2 |
| `ActionCommand` | `action` string (`@NotBlank`), `expectedVersion` long (nullable), `comment` string, `data` object, `documentIds` UUID[] | §3.5 |
| `RefItemUpdate` | `label` string (`@NotBlank`), `active` boolean (default true), `sortOrder` int (default 0), `meta` object (default `{}`) | §3.18 |
| `WorkflowDef` | see §4.3 | §3.13, §3.14 |
| multipart `file`, `docType` | see §3.8 | §3.8 |

### 4.2 Responses

| Model | Fields | Used by |
|---|---|---|
| `Me` | `id`, `name`, `roles[]` | §3.1 |
| `CaseOutcome` | `applicationId`, `status`, `version` (long) | §3.2, §3.5 |
| `CaseListItem` | `applicationId`, `idType`, `idValueMasked`, `status`, `reasonCode`, `assignedToName`, `createdAt`, `stageDueAt` | §3.3, §3.7 |
| `PageDto<T>` | `items[]`, `total` (long), `page`, `size` | §3.7 |
| `QueueSummary` | `code`, `label`, `count` | §3.6 |
| `CaseDetail` | `header` (`CaseHeader`), `statusLabel`, `stages[]` (`StageView`), `events[]` (`EventView`), `documents[]` (`DocView`), `actions[]` (`ActionOption`) | §3.4 |
| `UploadResult` | `id`, `docType`, `fileName`, `sizeBytes` | §3.8 |
| `GuestToken` | `token` | §3.10 |
| `RefItem` | `code`, `label`, `active`, `sortOrder`, `meta` | §3.17 |
| `VersionInfo` | `version`, `state`, `comment`, `createdBy`, `createdAt`, `activatedAt` | §3.12 |
| `DraftResult` | `version`, `warnings[]` | §3.14, §3.16 |
| `PublishResult` | `active` (the version now active), `warnings[]` | §3.15 |
| validator `Result` | `errors[]`, `warnings[]` (no `ok` field is serialised) | §3.13 |
| `ProblemDetail` + extras | `type` (default `about:blank`), `title`, `status`, `detail`, `code`, `details[]` (optional) | every error |

### 4.3 The workflow definition (`workflow/WorkflowDef.java`)

The workflow is data, stored as JSON in `cs_workflow_config.definition`. Top-level keys: `name`, `roles`, `intake`, `statuses`, `stages`, `actions`, `queues`. Unknown properties are ignored when reading (`@JsonIgnoreProperties(ignoreUnknown = true)`), so a misspelt key does **not** fail validation; it is silently dropped. **[risk]** Treat the validator result and a review of the diff as the control, not the parser.

| Element | Fields | Notes |
|---|---|---|
| `roles` (map keyed by logical role) | `label`, `keycloakRole`, `searchAll` | `searchAll` lets the role view every case. |
| `intake` | `roles[]`, `initialStatus`, `autoAction`, `assignee`, `hooks[]`, `notify`, `documentStage` | Governs `POST /cases`. |
| `statuses[]` | `code`, `label`, `description`, `terminal`, `final`, `brd` | `terminal` sets `closed_at` on the case when it is reached (`ActionServiceImpl` line 164). `final` only exempts the status from the dead-end check in the validator. |
| `stages[]` | `code`, `label`, `timer{days,onExpiry,extend{days,maxTimes}}`, `unitType` | A timer gives the stage a due date; `TimerService` runs `onExpiry`. |
| `actions[]` | `code`, `label`, `roles[]`, `from[]` (`["*"]` = any), `to`, `system`, `opens`, `closes[]`, `records`, `writesStage`, `extendTimer`, `assignee`, `hooks[]`, `notify`, `guards[]`, `commentRequired`, `documentStage`, `documentWhen`, `builtin`, `assignedOnly`, `fields[]`, `derived`, `brd` | See §6.4. |
| `assignee` | `strategy` (`ROUND_ROBIN`, `LEGAL_OWNER`, `KEEP`), `role`, `unitFrom`, `excludeReporter` | `to: "$SAME"` keeps the current status (used by `ADMIN_REASSIGN`). |
| `guards[]` | `type` (`stageData`, `caseField`), `stage`, `field`, `fields[]`, `equals`, `whenStatusIn[]`, `message` | Evaluated by `ActionServiceImpl`. |
| `fields[]` | `name`, `label`, `type` (`text`, `longtext`, `date`, `boolean`, `ref`, `number`), `required`, `refType`, `maxLength`, `requiredWhen`, `bind` | Drives both the form in the UI and server validation. |
| `queues[]` | `code`, `label`, `statuses[]`, `roles[]`, `scope` (`ASSIGNED`, `OWNED`, `ALL`, `REPORTER`) | |
| hooks (allowed values) | `SET_STOPLISTED`, `SEND_STATUS_MA`, `DEACTIVATE_ID`, `REACTIVATE_ID` | `WorkflowValidator.HOOKS`. |

---

## 5. Error Codes

Every error response is `application/problem+json` (RFC 7807) with the extra members `code` and, when there is more than one message, `details[]`. All codes below were found in the source; the **Verified** column says whether the code was also produced by a live call during this documentation work.

| HTTP | `code` | Raised by | Trigger | Verified live |
|---|---|---|---|---|
| 400 | `VALIDATION` | `@Valid` failure (`MethodArgumentNotValidException`) | Bean-validation failure on a body, e.g. missing `action`. `details[]` holds `field: message`. | Yes |
| 400 | `REQUEST_REJECTED` | `ApiExceptionHandler.request` | Malformed JSON, missing required query parameter or part, wrong parameter type (bad `page`, bad UUID, bad `{version}`), unreadable multipart. | Yes (type mismatch after commit `db6d1bf`) |
| 401 | *(none; empty or default body)* | Spring Security resource server | No, expired or invalid bearer token. The body is produced by Spring Security, not by `ApiExceptionHandler`. | Yes |
| 403 | `FORBIDDEN` | `ApiException.forbidden` | Role not allowed, not assigned, not an administrator, no mapped role. | Yes |
| 404 | `NOT_FOUND` | `ApiException.notFound` | Case, queue, document, dashboard or version not found, or not visible to the caller. Unknown URL paths return 404 `REQUEST_REJECTED`. | Yes |
| 405 | `REQUEST_REJECTED` | framework exceptions | Wrong HTTP method. | Yes |
| 415 | `REQUEST_REJECTED` | framework exceptions | Unsupported content type. | Not exercised |
| 409 | `STALE_VERSION` | `ActionServiceImpl` (expectedVersion check) and the optimistic-lock handler in `ApiExceptionHandler` | `expectedVersion` differs from the case version, or JPA `@Version` conflict. | Yes |
| 409 | `NOT_ALLOWED_IN_STATUS` | `ActionServiceImpl` | Action not defined for the current status. | Yes |
| 409 | `CASE_CLOSED` | `ActionServiceImpl` | Case already closed. | Not exercised |
| 409 | `NO_OPEN_STAGE` | `ActionServiceImpl` | Action must close/extend a stage that is not open. | Not exercised |
| 409 | `IDEMPOTENCY_KEY_USED` | `CaseServiceImpl` | Key already used by another user. | Not exercised |
| 409 | `ALREADY_OPEN` | `ApiExceptionHandler.integrity` | An open case already exists for the NIN/AIN (unique index `uq_cs_case_open_id`). | Yes |
| 409 | `NOT_A_DRAFT` | `WorkflowAdminServiceImpl` | Publishing a version that is not a draft. | Yes |
| 409 | `NO_OWNER` | `AssignmentServiceImpl` | `LEGAL_OWNER` assignment but the case has no owner. | Not exercised |
| 409 | `NO_ASSIGNEE_AVAILABLE` | `AssignmentServiceImpl` | No user in the pool (after exclusions). | Not exercised |
| 409 | `CONFLICT` | `ApiExceptionHandler.integrity` | A database constraint rejected the write and no more specific code applied. Hides the real cause from the client. | Seen once for an over-long email; fixed by validation (commit `fedebbc`) |
| 422 | `VALIDATION` | `ApiException.invalid` | Field rules in §3.2, §3.5, §3.18. `details[]` lists every failure. | Yes |
| 422 | `ID_NOT_FOUND` | `CaseServiceImpl` | Identity lookup found no such NIN/AIN. **With `INTEGRATION_MODE=stub` every id is found**, so this code cannot occur in the sandbox. | No |
| 422 | `DOB_MISMATCH` | `CaseServiceImpl` | Date of birth differs from the register and `DOB_MISMATCH_BLOCKS=true`. Cannot occur with the stub. | No |
| 422 | `DOCUMENTS_REQUIRED` | `CaseServiceImpl` (line 72) and `ActionServiceImpl` (line 284) | Mandatory document categories missing. | Yes |
| 422 | `DOCUMENT_NOT_AVAILABLE` | `DocumentServiceImpl.attach` | Document not found, not yours, or already attached. | Not exercised |
| 422 | `FILE_TYPE` | `DocumentServiceImpl.upload` | Extension not allowed or content does not match. | Yes |
| 422 | `FILE_TOO_LARGE` | `DocumentServiceImpl.upload` | Over `UPLOAD_MAX_MB`. | Not exercised (nginx/Spring would reject above 12 MB first) |
| 422 | `UNKNOWN_ACTION` | `ActionServiceImpl` | Action code not in the case's workflow version. | Yes |
| 422 | `COMMENT_REQUIRED` | `ActionServiceImpl` | Action requires a comment. | Not exercised |
| 422 | `GUARD_FAILED` | `ActionServiceImpl` | A guard's condition is not met (e.g. interview outcome not recorded). | Not exercised |
| 422 | `EXTENSION_EXHAUSTED` | `ActionServiceImpl` | Stage timer already extended `maxTimes`. | Not exercised |
| 422 | `UNKNOWN_USER` | `ActionServiceImpl` | Target user of `ADMIN_REASSIGN` not in the user directory. | Not exercised |
| 422 | `INVALID_WORKFLOW` | `WorkflowAdminServiceImpl` | Draft or publish with validation errors. | Yes (earlier build) |
| 422 | `BAD_DEFINITION` | `WorkflowJson.parse` | Definition cannot be read as `WorkflowDef`. | Not exercised |
| 500 | `INTERNAL` | catch-all handler | Any unhandled exception. Details are logged server-side with the correlation id and not returned. | Yes (prior to fixes) |
| 503 | `REPORTS_DISABLED` | `ReportServiceImpl` | `SUPERSET_URL` not set. | Not exercised |
| 503 | `NO_ACTIVE_WORKFLOW` | `WorkflowServiceImpl` | No ACTIVE row in `cs_workflow_config`. | Not exercised |

**Notes on consistency.** `ALREADY_OPEN` is detected by matching the text of the database error for index `uq_cs_case_open_id`; if that index is renamed the client would get `CONFLICT` instead. The same word `VALIDATION` is used with two different statuses: 400 for bean validation of a body (framework-generated) and 422 for business field rules. A client should switch on `code` **and** `status`. 401 responses do not follow the ProblemDetail format **[observed, see §3 examples]**.


---

## 6. Business Rules

Rules are either **in code** (`java`), **in the workflow definition** (`workflow-v1.json`, changeable by an administrator without a release), **in reference data** (`cs_ref_data`, changeable at run time) or **in the database** (constraint). The source column says which. "BRD" references are copied from the workflow file's own `brd` fields; the BRD itself was not re-read for this document, so those references are **not verified here**.

### 6.1 Rules enforced in code or the database

| # | Rule | Source | Result when broken |
|---|---|---|---|
| R1 | Only roles listed in `intake.roles` may create a case. | java + workflow | 403 `FORBIDDEN` |
| R2 | One open case per NIN/AIN (`closed_at IS NULL`). | DB index `uq_cs_case_open_id` | 409 `ALREADY_OPEN` |
| R3 | `Idempotency-Key` unique across all cases and reusable only by the same reporter. | DB index `uq_cs_case_idem` + java | 409 `IDEMPOTENCY_KEY_USED` |
| R4 | `idType` ∈ {NIN, AIN}; `idValue` ≤ 50 characters. | java + DB check | 422 `VALIDATION` |
| R5 | Reason and requesting entity must be active reference values; "OTHER" needs a comment / entity name. | java + DB checks | 422 `VALIDATION` |
| R6 | `termsAccepted` must be true. | java | 422 `VALIDATION` |
| R7 | Mandatory documents for the stage and id type must be present. | reference data `DOC_REQUIREMENT` (`meta.mandatory` = true, `meta.appliesTo` = `ALL` or the id type) | 422 `DOCUMENTS_REQUIRED` |
| R8 | A document can be attached once (state STAGED → ATTACHED). **The uploader is not checked when attaching** (`DocumentServiceImpl.attach` selects by id and state only); anyone who knows a staged document's UUID could attach it to their own case. UUIDs are random, so the exposure is low, but see §19. | java + DB state | 422 `DOCUMENT_NOT_AVAILABLE` |
| R9 | Upload type, size, magic bytes; file name sanitised. | java + reference settings | 422 `FILE_TYPE` / `FILE_TOO_LARGE` |
| R10 | Application id format `<prefix>-<yyyy>-<9 digits>`; sequence never reused. | DB function `cs_next_application_id()` | n/a |
| R11 | Every action runs under a row lock; optional `expectedVersion` must match. | java | 409 `STALE_VERSION` |
| R12 | A closed case accepts no action. | java | 409 `CASE_CLOSED` |
| R13 | A case is viewable only by roles with `searchAll`, the assignee, owner or reporter; otherwise it does not exist for the caller. | `CaseAccessPolicyImpl` | 404 |
| R14 | Only the assignee may act (except actions with `assignedOnly=false`; `SYSTEM_ADMIN` is exempt). | java + workflow | 403 `FORBIDDEN` |
| R15 | Stage timers: when a timed stage is opened `due_at` = now + `days`; after expiry `TimerServiceImpl.fireDueTimers` runs `onExpiry`; `extendTimer` may be used `maxTimes` times. | workflow + java | 422 `EXTENSION_EXHAUSTED` |
| R16 | Cases keep the workflow version they were created with. | java (`cs_case.workflow_version`) | n/a |
| R17 | Only one workflow version is ACTIVE; only a DRAFT can be published; a workflow with validation errors cannot be saved. | DB partial index + java | 409 / 422 |
| R18 | Event log is append-only (no update/delete code path exists). It is **not** enforced by DB privileges in this build. | java | n/a |

### 6.2 Settings read from reference data (`SETTING` type)

Seed values from `V2__seed_ref_data.sql`; each can be changed through §3.18 without a release. Only those with a code reader are "effective".

| Code | Seed value | Read by code? |
|---|---|---|
| `UPLOAD_MAX_MB` | 10 | Yes |
| `UPLOAD_ALLOWED_TYPES` | `pdf,jpg,png` | Yes |
| `UPLOAD_MAX_FILES` | 10 | **No code reads it** |
| `DOB_MANDATORY` | false | Yes |
| `DOB_MISMATCH_BLOCKS` | true | Yes |
| `APPLICATION_ID_PREFIX` | `CSP` | Yes (SQL function) |
| `TNC_VERSION` | `TNC-v0-DUMMY` (a dummy value; the real text/version is a client decision) | Yes (stored in `attrs.tncVersion`) |

### 6.3 Roles in the seeded workflow

| Logical role | Keycloak role | `searchAll` |
|---|---|---|
| `LEGAL_OFFICER` | `CAN_LEGAL_OFFICER` | Yes |
| `LEGAL_SUPERVISOR` | `CAN_LEGAL_SUPERVISOR` | Yes |
| `DISTRICT_OFFICER` | `CAN_DISTRICT_OFFICER` | No |
| `EXECUTIVE_DIRECTOR` | `CAN_EXECUTIVE_DIRECTOR` | Yes |
| `STOPLIST_SUBMITTER` | `CAN_STOPLIST_SUBMITTER` | No |
| `SYSTEM_ADMIN` | `CAN_ADMIN` | Yes |
| `AUDITOR` | `CAN_AUDITOR` | Yes |

Source: `roles` in `src/main/resources/workflow/workflow-v1.json`. The mapping can be changed by publishing a new workflow version; the Keycloak realm must define the same role names.

### 6.4 Action catalog (generated from `workflow-v1.json`)

Fields: `name:type`, `*` = required, `(REF_TYPE)` = reference-data type. Every action also accepts `comment`, `documentIds` and `expectedVersion` where applicable (§3.5). Statuses in `from` are those from which the action may start. **Derived** actions are marked in the file as working decisions that are *not* in the BRD and not client-confirmed (the validator prints a warning for them on every save).

| Action | Roles | From | To | Assignee | Fields | Guards | Effects |
|---|---|---|---|---|---|---|---|
| `REVIEW` | SYSTEM | STOP_LISTED | `UNDER_REVIEW` | KEEP | - | - | system (not callable via API) |
| `ISSUE_NOTICE` | LEGAL_OFFICER, LEGAL_SUPERVISOR | UNDER_REVIEW, INTERVIEW_SCHEDULED, INTERVIEW_PENDING, DISTRICT_REVIEW_COMPLETED, ESCALATED | `NOTICE_ISSUED` | LEGAL_OWNER | comment:longtext | stageData INTERVIEW [notes] | opens NOTICE; closes INTERVIEW,ESCALATION; notify NOTICE_ISSUED |
| `FLAG_INTERVIEW` | LEGAL_OFFICER, LEGAL_SUPERVISOR | UNDER_REVIEW, DISTRICT_REVIEW_COMPLETED, ESCALATED | `INTERVIEW_SCHEDULED` | LEGAL_OWNER | interviewReason:ref*(INTERVIEW_REASON), interviewDate:date, venue:text, comment:longtext | - | opens INTERVIEW; closes ESCALATION; notify INTERVIEW_SCHEDULED |
| `FORWARD_DISTRICT` | LEGAL_OFFICER, LEGAL_SUPERVISOR | UNDER_REVIEW, ESCALATED | `DISTRICT_REVIEW` | ROUND_ROBIN | unitCode:ref*(UNIT), comment:longtext | - | opens DISTRICT_REVIEW; closes ESCALATION |
| `SUBMIT_TO_LEGAL` | DISTRICT_OFFICER | DISTRICT_REVIEW | `DISTRICT_REVIEW_COMPLETED` | LEGAL_OWNER | comment:longtext* | - | closes DISTRICT_REVIEW; comment required |
| `ESCALATE` | LEGAL_OFFICER | UNDER_REVIEW, DISTRICT_REVIEW_COMPLETED | `ESCALATED` | ROUND_ROBIN | escalationReason:ref*(ESCALATION_REASON), comment:longtext | - | opens ESCALATION |
| `CANCEL_ALIEN` | LEGAL_OFFICER, LEGAL_SUPERVISOR | UNDER_REVIEW, ESCALATED | `CANCELLED` | KEEP | cancelReason:ref*(ALIEN_CANCEL_REASON), cardSurrender:ref*(CARD_SURRENDER), comment:longtext | caseField | closes ESCALATION; records CANCELLATION; hooks DEACTIVATE_ID; notify CANCELLATION_APPROVED |
| `CANCEL_DEFECT` | LEGAL_OFFICER, LEGAL_SUPERVISOR | UNDER_REVIEW, ESCALATED | `CANCELLED` | KEEP | defectReason:ref*(DEFECT_REASON), cardSurrender:ref*(CARD_SURRENDER), comment:longtext | - | closes ESCALATION; records CANCELLATION; hooks DEACTIVATE_ID; notify CANCELLATION_APPROVED |
| `REJECT` | LEGAL_OFFICER, LEGAL_SUPERVISOR | UNDER_REVIEW, DISTRICT_REVIEW_COMPLETED, ESCALATED | `CLEARED` | KEEP | rejectionReason:ref*(REJECTION_REASON), comment:longtext | - | closes ESCALATION; records REJECTION; notify CANCELLATION_REJECTED |
| `RECORD_NOTICE_SERVICE` | LEGAL_OFFICER, LEGAL_SUPERVISOR | NOTICE_ISSUED, NOTICE_PENDING | `$SAME` | KEEP | served:boolean*, publicationName:text, publicationDate:date, pageNumber:text | - | - |
| `RECORD_INTERVIEW` | LEGAL_OFFICER, LEGAL_SUPERVISOR | INTERVIEW_SCHEDULED, INTERVIEW_PENDING | `$SAME` | KEEP | appeared:boolean*, interviewDate:date*, notes:longtext* | - | - |
| `KEEP_PENDING_NOTICE` | LEGAL_OFFICER, LEGAL_SUPERVISOR | NOTICE_ISSUED | `NOTICE_PENDING` | KEEP | comment:longtext | stageData NOTICE [served] | - |
| `KEEP_PENDING_INTERVIEW` | LEGAL_OFFICER, LEGAL_SUPERVISOR | INTERVIEW_SCHEDULED | `INTERVIEW_PENDING` | KEEP | comment:longtext | stageData INTERVIEW [notes] | - |
| `CLEAR_FLAG` | LEGAL_OFFICER, LEGAL_SUPERVISOR | INTERVIEW_SCHEDULED, INTERVIEW_PENDING | `CLEARED` | KEEP | comment:longtext | stageData INTERVIEW [notes] | closes INTERVIEW; notify CANCELLATION_REJECTED |
| `CLEAR_NOTICE` | LEGAL_OFFICER, LEGAL_SUPERVISOR | NOTICE_ISSUED, NOTICE_PENDING | `CLEARED` | KEEP | comment:longtext | stageData NOTICE [served] | closes NOTICE; notify CANCELLATION_REJECTED |
| `CANCEL_RECORD` | LEGAL_OFFICER, LEGAL_SUPERVISOR | NOTICE_ISSUED, NOTICE_PENDING | `CANCELLED` | KEEP | comment:longtext | stageData NOTICE [served] | closes NOTICE; hooks DEACTIVATE_ID; notify CANCELLATION_APPROVED |
| `AUTO_EXPIRY_180` | SYSTEM | NOTICE_ISSUED, NOTICE_PENDING | `AUTO_CANCELLED` | KEEP | - | - | system (not callable via API); closes NOTICE; hooks DEACTIVATE_ID; notify AUTO_CANCELLED |
| `AUTO_EXPIRY_30` | SYSTEM | INTERVIEW_SCHEDULED, INTERVIEW_PENDING | `NOTICE_ISSUED` | LEGAL_OWNER | - | - | system (not callable via API); opens NOTICE; closes INTERVIEW; notify NOTICE_ISSUED |
| `REQUEST_REVERSAL` | LEGAL_OFFICER | CANCELLED, AUTO_CANCELLED | `REVERSAL_PENDING` | ROUND_ROBIN | reversalReason:ref*(REVERSAL_REASON), reRegistrationRequired:boolean*, comment:longtext* | - | opens REVERSAL; notify REVERSAL_SUBMITTED; assignedOnly=false; comment required |
| `ED_APPROVE` | EXECUTIVE_DIRECTOR | REVERSAL_PENDING | `REVERSAL_APPROVED` | KEEP | comment:longtext | stageData REVERSAL | closes REVERSAL; hooks REACTIVATE_ID; notify REVERSAL_APPROVED |
| `ED_APPROVE_REREG` | EXECUTIVE_DIRECTOR | REVERSAL_PENDING | `RE_REGISTRATION_PENDING` | KEEP | comment:longtext | stageData REVERSAL | closes REVERSAL; notify REVERSAL_APPROVED |
| `ED_REJECT` | EXECUTIVE_DIRECTOR | REVERSAL_PENDING | `REVERSAL_REJECTED` | KEEP | comment:longtext* | - | closes REVERSAL; notify REVERSAL_REJECTED; comment required |
| `REREG_APPROVED` | SYSTEM | RE_REGISTRATION_PENDING | `REVERSAL_APPROVED` | KEEP | - | - | system (not callable via API); hooks REACTIVATE_ID; notify REREG_APPROVED |
| `REREG_REJECTED` | SYSTEM | RE_REGISTRATION_PENDING | `$SAME` | KEEP | - | - | system (not callable via API); notify REREG_REJECTED |
| `ADMIN_REASSIGN` | SYSTEM_ADMIN | any open status | `$SAME` | - | assigneeId:text*, comment:longtext* | - | builtin REASSIGN; assignedOnly=false; comment required |

Statuses (16): `STOP_LISTED`, `UNDER_REVIEW`, `INTERVIEW_SCHEDULED`, `INTERVIEW_PENDING`, `NOTICE_ISSUED`, `NOTICE_PENDING`, `DISTRICT_REVIEW`, `DISTRICT_REVIEW_COMPLETED`, `ESCALATED`, `CLEARED` (terminal, final), `CANCELLED`, `AUTO_CANCELLED`, `REVERSAL_PENDING`, `REVERSAL_APPROVED` (terminal, final), `REVERSAL_REJECTED` (final), `RE_REGISTRATION_PENDING`. Only `CLEARED` and `REVERSAL_APPROVED` have `terminal=true`, so only these two set `closed_at` (a case in `CANCELLED` is therefore still "open" for R2 until it reaches one of them; this follows from the seed file and `ActionServiceImpl` line 175 and was not tested end to end — **confirm with the business**, §19.2 item 6).

Queues (11): `REVIEW`, `INTERVIEW`, `NOTICE`, `DISTRICT`, `DISTRICT_REFERRED`, `ESCALATED`, `REVERSAL_ELIGIBLE`, `REVERSAL_DECISION`, `REVERSAL_TRACK`, `ALL`, `SUBMITTED` — scopes `ASSIGNED`, `OWNED`, `REPORTER` or `ALL` as defined in the file.

### 6.5 Rules that are **not** implemented

* No limit on the number of documents per case (`UPLOAD_MAX_FILES` unused).
* No format validation of e-mail or phone numbers (length only).
* No second approver for publishing a workflow, and no dry run against existing cases.
* No rate limiting in the application or in the bundled nginx.
* No read-access audit (only state changes write to `cs_case_event`).

---

## 7. Execution Workflows

Sequence diagrams show the real call path. Class names are the real classes; a step marked *(stub)* uses `StubGateways` in the compose stack.

### 7.1 Submit a stop-listing (`POST /cases`)

```mermaid
sequenceDiagram
    autonumber
    participant UI as Client / UI
    participant GW as nginx (/api)
    participant SEC as Security filter chain
    participant C as CaseController
    participant S as CaseServiceImpl
    participant ID as IdentityLookup (stub)
    participant D as DocumentServiceImpl
    participant A as AssignmentServiceImpl
    participant DB as PostgreSQL
    participant ACT as ActionServiceImpl
    UI->>GW: POST /api/v1/cases (Bearer, Idempotency-Key)
    GW->>SEC: proxy
    SEC->>SEC: verify JWT, map roles, set X-Correlation-Id
    SEC->>C: Actor resolved
    C->>S: create(actor, request, key)
    S->>S: role check, key format
    S->>DB: find case by Idempotency-Key
    alt key already used by same reporter
        S-->>UI: 201 original CaseOutcome
    end
    S->>S: validate fields (collect all errors)
    S->>ID: lookup(idType, idValue)
    S->>D: checkDocuments(mandatory categories)
    S->>A: pick Legal Officer (ROUND_ROBIN, lock cursor row)
    S->>DB: saveAndFlush(cs_case)
    alt open case exists
        DB-->>S: unique violation uq_cs_case_open_id
        S-->>UI: 409 ALREADY_OPEN
    end
    S->>D: attach(documentIds)
    S->>DB: insert cs_case_event (SUBMIT) + cs_outbox (HOOK, NOTIFY)
    S->>ACT: run autoAction REVIEW (system)
    ACT->>DB: update status UNDER_REVIEW, event, outbox
    S-->>UI: 201 {applicationId, status, version}
```

The whole method runs in one transaction. If any step throws, nothing (including the staged-document link) is committed.

### 7.2 Perform an action (`POST /cases/{id}/actions`)

```mermaid
sequenceDiagram
    autonumber
    participant UI as Client / UI
    participant C as CaseController
    participant S as CaseServiceImpl
    participant P as CaseAccessPolicy
    participant E as ActionServiceImpl
    participant DB as PostgreSQL
    UI->>C: POST /cases/{applicationId}/actions {action, expectedVersion, data}
    C->>S: act(actor, applicationId, command)
    S->>DB: find by applicationId
    S->>P: requireView
    P-->>UI: 404 if not visible
    S->>E: execute(caseId, action, expectedVersion, actor, input)
    E->>DB: SELECT ... FOR UPDATE (lockById)
    E->>E: expectedVersion, action, system flag, closed, status
    E->>E: role, assignment, fields, comment, guards, documents
    E->>E: resolve next assignee
    E->>DB: close/open stage rows, update cs_case
    E->>DB: insert cs_case_event, cs_outbox rows
    E-->>UI: 200 {applicationId, status, version}
```

Any rule failure throws `ApiException`; the transaction rolls back and the row lock is released.

### 7.3 Outbox dispatch (background)

```mermaid
sequenceDiagram
    participant J as Scheduler (every 5 s)
    participant O as OutboxServiceImpl
    participant DB as PostgreSQL
    participant G as Gateways (stub)
    J->>O: deliverBatch() (repeated while it returns > 0)
    O->>DB: claimDue: FOR UPDATE SKIP LOCKED, limit 20
    loop each row
        O->>G: HOOK (SET_STOPLISTED, SEND_STATUS_MA, DEACTIVATE_ID, REACTIVATE_ID) or NOTIFY
        alt success
            O->>DB: state SENT, sent_at
        else failure
            O->>DB: attempts+1, next_attempt_at = now + min(30*2^min(attempts,10), 3600) s, last_error
            Note over O,DB: state FAILED, and after 8 attempts state DEAD
        end
    end
```

Several service instances can run this at the same time without sending a message twice because of `SKIP LOCKED` and the unique `dedupe_key`. There is no API to re-drive a `DEAD` row (§19).

### 7.4 Timer expiry (background)

```mermaid
sequenceDiagram
    participant J as Scheduler (cron every 5 min)
    participant T as TimerService
    participant DB as PostgreSQL
    participant E as ActionServiceImpl
    J->>T: fireDueTimers()
    T->>DB: try advisory transaction lock 7201001
    alt another instance holds the lock
        T-->>J: return 0 (skip, partitions not touched either)
    end
    T->>DB: find OPEN stages with due_at <= now (batch 200)
    loop each due stage
        T->>E: executeSystem(caseId, onExpiry) in its own REQUIRES_NEW transaction
        Note over T,E: a failure is logged and counted, the loop continues
    end
    T->>DB: ensureEventPartitions(12)
    Note over T,DB: the lock is released when the outer transaction ends
```

### 7.5 Publish a workflow version

```mermaid
sequenceDiagram
    autonumber
    participant A as Administrator
    participant W as WorkflowController
    participant S as WorkflowAdminServiceImpl
    participant V as WorkflowValidator
    participant DB as PostgreSQL
    A->>W: POST /admin/workflow/drafts
    W->>S: saveDraft(def)
    S->>V: validate
    V-->>S: errors, warnings
    alt errors
        S-->>A: 422 INVALID_WORKFLOW
    end
    S->>DB: insert cs_workflow_config (state DRAFT)
    A->>W: POST /admin/workflow/{v}/publish
    W->>S: publish(v)
    S->>DB: current ACTIVE -> RETIRED, flush
    S->>DB: target -> ACTIVE (partial unique index guarantees one)
    S->>S: refresh in-memory cache
    S-->>A: 200 {active, warnings}
```

### 7.6 Authentication and role mapping

```mermaid
sequenceDiagram
    participant U as User
    participant K as Keycloak
    participant UI as cancellation-ui
    participant N as nginx
    participant S as cancellation-service
    U->>UI: open app
    UI->>K: OIDC authorization code + PKCE
    K-->>UI: access token (realm_access.roles)
    UI->>N: /api/v1/... Bearer token
    N->>S: proxy
    S->>K: fetch JWKS (cached by Spring)
    S->>S: validate signature, issuer, expiry
    S->>S: realm_access.roles -> ROLE_x -> logical roles via workflow keycloakRole
```

*(The PKCE detail is how the UI client is configured in the realm export; it was observed working in a headless-browser login during this project but the realm settings were not re-read for this document.)*

---

## 8. Database Interactions

### 8.1 Tables (from `V1__schema.sql`)

| Table | Purpose | Entity | Repository |
|---|---|---|---|
| `cs_case` | Current state of each case | `CaseEntity` | `CaseRepository` |
| `cs_stage_record` | One row per stage visit; PK `(case_id, seq)` | `StageRecordEntity` (`StageRecordKey`) | `StageRecordRepository` |
| `cs_case_event` | Append-only history, monthly partitions, PK `(id, at)` | `CaseEventEntity` | `CaseEventRepository` |
| `cs_document` | Document metadata, state STAGED / ATTACHED / DELETED | `DocumentEntity` | `DocumentRepository` |
| `cs_outbox` | Pending side effects, `dedupe_key` unique | `OutboxEntity` | `OutboxRepository` |
| `cs_ref_data` | All reference data and settings, PK `(type, code)` | `RefDataEntity` (`RefDataKey`) | `RefDataRepository` |
| `cs_workflow_config` | Versioned workflow JSON | `WorkflowConfigEntity` | `WorkflowConfigRepository` |
| `cs_assignment_cursor` | Round-robin position per pool | `AssignmentCursorEntity` | `AssignmentCursorRepository` |
| views `v_case_summary` etc. | Read-only reporting for Superset | none | Superset only |

Flyway: `V1` schema, `V2` reference data (103 inserts), `V3` workflow seed. Hibernate runs with `ddl-auto: validate`, so the entity model must match the schema at start-up.

### 8.2 Field → DTO → entity → column: create case

| JSON field | DTO | Entity property (`CaseEntity`) | Column in `cs_case` |
|---|---|---|---|
| `idType` | `CreateCaseRequest.idType` | `idType` | `id_type` (CHECK NIN/AIN) |
| `idValue` | `idValue` | `idValue` | `id_value` varchar(50) |
| `dateOfBirth` | `dateOfBirth` | `dateOfBirth` | `date_of_birth` date |
| `reasonCode` | `reasonCode` | `reasonCode` | `reason_code` varchar(80) |
| `reasonComment` | `reasonComment` | `reasonComment` | `reason_comment` text |
| `requestingEntity` | `requestingEntity` | `requestingEntity` | `requesting_entity` varchar(80) |
| `requestingEntityOther` | `requestingEntityOther` | `requestingEntityOther` | `requesting_entity_other` varchar(200) |
| `contactEmail` | `contactEmail` | `contactEmail` | `contact_email` varchar(254) |
| `contactCountryCode` | `contactCountryCode` | `contactCountryCode` | `contact_country_code` varchar(10) |
| `contactPhone` | `contactPhone` | `contactPhone` | `contact_phone` varchar(30) |
| `documentIds[]` | `documentIds` | — | `cs_document.case_id`, `state`, `stage_seq` updated |
| `termsAccepted` | `termsAccepted` | `attrs` (JSON) | `attrs.tncVersion` = current `TNC_VERSION` |
| header `Idempotency-Key` | — | `idempotencyKey` | `idempotency_key` |
| *(server)* | — | `applicationId` | `application_id` (from `cs_next_application_id()`) |
| *(server)* | — | `status`, `workflowVersion` | `status`, `workflow_version` |
| *(token)* | — | `reporterId`, `reporterName`, `createdBy` | `reporter_id`, `reporter_name`, `created_by` |
| *(server)* | — | `assignedTo*`, `ownerId`/`ownerName`/`ownerRole` | `assigned_to_*`, `owner_*` |
| *(server)* | — | `version` (`@Version`) | `version` |
| *(server)* | — | timestamps | `created_at`, `updated_at`, `updated_by` |

Response mapping: `CaseOutcome.applicationId` ← `application_id`, `status` ← `status`, `version` ← `version`. In `CaseHeader`, `reporterName` ← `reporter_name`, `stageDueAt` ← `stage_due_at`, etc. (one-to-one with the columns above). `CaseListItem.idValueMasked` is computed in `CaseMapper`, not stored.

### 8.3 What each endpoint reads and writes

| Endpoint | Reads | Writes |
|---|---|---|
| `GET /me` | `cs_workflow_config` (cached) | — |
| `POST /cases` | `cs_case` (idempotency), `cs_ref_data` (reasons, entities, settings, doc requirements), `cs_assignment_cursor`, `cs_document`, `cs_workflow_config` | `cs_case`, `cs_document`, `cs_case_event`, `cs_outbox`, `cs_assignment_cursor` |
| `GET /cases?q=` | `cs_case` (`ix_cs_case_id_value`, `application_id` unique) | — |
| `GET /cases/{id}` | `cs_case`, `cs_stage_record`, `cs_case_event`, `cs_document`, `cs_ref_data` | — |
| `POST /cases/{id}/actions` | all of the above plus `cs_workflow_config` | `cs_case`, `cs_stage_record`, `cs_case_event`, `cs_outbox`, `cs_document`, `cs_assignment_cursor` |
| `GET /queues`, `/queues/{c}/cases` | `cs_case` (indexes `ix_cs_case_queue`, `_assignee`, `_owner`, `_reporter`) | — |
| `POST /documents` | `cs_ref_data` | `cs_document` + file in the object store |
| `GET /documents/{id}/content` | `cs_document`, `cs_case` | — |
| `GET /ref-data/{type}` | `cs_ref_data` | — |
| `PUT /admin/ref-data/{t}/{c}` | `cs_ref_data` | `cs_ref_data` |
| `GET/POST /admin/workflow/*` | `cs_workflow_config` | `cs_workflow_config` |
| `GET /reports/guest-token` | none | none (calls Superset) |

### 8.4 Locks, transactions and indexes that matter

* `CaseRepository.lockById` — pessimistic write lock; serialises actions on one case.
* `AssignmentCursorRepository` — row lock per pool key for round-robin.
* `OutboxRepository.claimDue` — `FOR UPDATE SKIP LOCKED`.
* `MaintenanceRepository` — advisory lock `7201001`, `cs_next_application_id()`, `ensureEventPartitions(n)`.
* Transaction boundaries are on the service methods (`@Transactional`); controllers hold none. Open-session-in-view is off, so lazy loading outside a service method fails by design.
* Unique indexes that act as business rules: `uq_cs_case_open_id`, `uq_cs_case_idem`, `uq_cs_workflow_one_active`, `cs_outbox.dedupe_key`.
* **[Performance, not measured]** The pasted `EXPLAIN` from the user's other database is unrelated to this schema. No load test has been run on this service.


---

## 9. Microservice and External Integrations

| Integration | Direction | Protocol / auth | Used for | Configuration | Failure behaviour | Status |
|---|---|---|---|---|---|---|
| **Keycloak** (token validation) | inbound tokens | OIDC / JWT bearer; signature verified against the issuer's JWKS | Authenticating every `/api/**` call | `OIDC_ISSUER_URI` | Invalid token → 401. If the issuer is unreachable at start-up the service cannot validate tokens. | Verified end to end in the sandbox |
| **Keycloak Admin API** (`KeycloakUserDirectory`) | outbound | HTTPS, OAuth2 client-credentials (`client_id`/`client_secret`), `GET /admin/realms/{realm}/roles/{role}/users?max=1000`, `GET /admin/realms/{realm}/users/{id}` | Building assignment pools (users in a role, optionally filtered by user attribute `unit`) and checking a user exists for `ADMIN_REASSIGN` | `DIRECTORY_TYPE=keycloak`, `KEYCLOAK_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_CLIENT_ID`, `KEYCLOAK_CLIENT_SECRET` | `RestClient.create()` — **no connect/read timeout, no retry, no circuit breaker**. Pools are capped at 1000 users per role. A Keycloak error during case creation becomes 500 `INTERNAL` and the transaction rolls back. | **Not verified**: the compose stack uses `DIRECTORY_TYPE=static` |
| **Static user directory** (`StaticUserDirectory`) | in process | none | Sandbox pools | `DIRECTORY_TYPE=static` | n/a | Verified (sandbox) |
| **Apache Superset** (`ReportServiceImpl`) | outbound | HTTP, `POST /api/v1/security/login` then `POST /api/v1/security/guest_token/` | Embedded-dashboard guest tokens | `SUPERSET_URL`, `SUPERSET_USER`, `SUPERSET_PASSWORD`, `SUPERSET_DASHBOARDS` | No timeout or retry; failures give 500 `INTERNAL`. | **Not verified**: no dashboards authored |
| **Identity register (MOSIP / ID Repository)** (`Gateways.IdentityLookup`) | outbound | — | Confirm the NIN/AIN exists and read date of birth | — | **No real adapter exists.** `INTEGRATION_MODE=stub` always answers "found, status ACTIVE, no date of birth". With any other mode the application **refuses to start** (no bean). | **Not built** |
| **ID lifecycle** (`Gateways.IdLifecycle`) | outbound via outbox | — | `SET_STOPLISTED`, `SEND_STATUS_MA`, `DEACTIVATE_ID`, `REACTIVATE_ID` | — | Stub logs and succeeds. | **Not built** |
| **Notifier** (`Gateways.Notifier`) | outbound via outbox | — | E-mail and SMS from `NOTIFICATION_TEMPLATE` rows | — | Stub logs the channel only. A recipient that is blank, or an event with no template, is skipped silently. | **Not built** |
| **Object store** (`LocalObjectStore`) | local | file system under `DOCUMENT_PATH` (default `./data/documents`; the compose stack mounts a volume) | Document content | `DOCUMENT_PATH` | I/O errors surface as 500. A path-traversal guard rejects keys that escape the base directory. | Verified locally; **a single node only** — several instances need a shared volume or a different `ObjectStore` implementation. |
| **PostgreSQL 16** | outbound | JDBC, Hikari pool 20 (`DB_POOL_SIZE`), connection timeout 5 s | All state | `DB_URL`, `DB_USER`, `DB_PASSWORD`, `DB_SCHEMA` | Pool exhaustion → request waits up to 5 s, then 500. | Verified |
| **nginx** (UI container) | inbound | proxies `/api/` to the service; `client_max_body_size 12m`, `proxy_read_timeout 60s` | The only published entry point in the compose stack | `deploy/` files | No rate limiting, no TLS in the bundled stack. | Verified |

There are no calls to other business microservices. **[not found in the code]**: service discovery, a gateway other than nginx, a message broker client, Feign, or resilience4j.

---

## 10. Event-Driven Integrations

**There is no Kafka, RabbitMQ, CDC or other broker in this service** (checked in `pom.xml` and the source). Asynchronous work is done with a transactional outbox in PostgreSQL.

### 10.1 Outbox (`cs_outbox`)

| Aspect | Behaviour |
|---|---|
| Producer | `CaseServiceImpl.create` and `ActionServiceImpl.apply`, in the same transaction as the state change. |
| Kinds | `HOOK` (payload `hook`, `applicationId`, `status`) and `NOTIFY` (payload `event`, `applicationId`). Any other kind throws `IllegalStateException` and is retried until DEAD. |
| Idempotency | Unique `dedupe_key`, `<caseId>:<eventSeq>:<KIND>:<name>`; a duplicate insert is rejected by the database. |
| Consumer | `Schedulers.deliverOutbox` every 5 s (`cancellation.outbox.poll-millis`), batches of 20, drained until empty. |
| Delivery guarantee | At least once. Consumers of the stub or future real adapters must tolerate repeats. |
| Retry | exponential: `min(30 · 2^min(attempts,10), 3600)` seconds; after **8** attempts (`cancellation.outbox.max-attempts`) the row becomes `DEAD`. |
| Ordering | Not guaranteed across rows. |
| Metrics | `cancellation.outbox.sent` and `cancellation.outbox.failed`, tagged `kind`. |
| Operations | Rows can be inspected in SQL (`state`, `attempts`, `last_error`). **There is no API or job to retry a DEAD row**; a manual `UPDATE` is the only way (§19). |

### 10.2 Audit events (`cs_case_event`)

Every create and action writes one row (`event_seq` increases per case). It is a database table only; nothing is published from it. Partitions are monthly and created 12 months ahead by the timer job. The column `correlation_id` carries the request's `X-Correlation-Id`.

### 10.3 Timers

Stage timers (§7.4) are polling-based: a cron every 5 minutes (`cancellation.timers.cron`, default `0 */5 * * * *`), so an expiry can run up to roughly 5 minutes after `due_at`.

---

## 11. Security

### 11.1 Authentication

* Bearer JWT from Keycloak; the service is an OAuth2 resource server (`spring.security.oauth2.resourceserver.jwt.issuer-uri`).
* The token's `realm_access.roles` become authorities `ROLE_<name>`. Logical workflow roles are derived through `roles.<R>.keycloakRole` of the **active** workflow (`ActorResolver`). A user with no mapped role gets 403 on `/me` and on anything that needs a role.
* Sessions are stateless; CSRF protection is off (appropriate for bearer tokens, not for cookies — none are used).

### 11.2 URL rules (`SecurityConfig`)

| Path | Rule |
|---|---|
| `/actuator/health/**`, `/actuator/info` | public |
| `/actuator/**` (including `/actuator/prometheus`) | `ROLE_CAN_ADMIN` |
| `/api/**` | any authenticated user; the role check is then done in the service layer |
| anything else | denied |

### 11.3 Headers and CORS

`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`. CORS is configured for `/api/**` only, with the origins in `CORS_ORIGINS` (default `http://localhost:4200`). `X-Correlation-Id` is read or generated by a filter with the highest precedence and returned on every response. No `Strict-Transport-Security` header is set by the service (TLS is not terminated in the bundled stack).

### 11.4 Authorisation matrix (seeded workflow)

| Capability | Who |
|---|---|
| Submit a case | `STOPLIST_SUBMITTER`, `LEGAL_OFFICER` |
| View any case | roles with `searchAll` (`LEGAL_OFFICER`, `LEGAL_SUPERVISOR`, `EXECUTIVE_DIRECTOR`, `SYSTEM_ADMIN`, `AUDITOR`) |
| View a case otherwise | its assignee, owner or reporter |
| Perform an action | role listed on the action **and** (unless `assignedOnly=false`) the assignee; `SYSTEM_ADMIN` bypasses the assignment test |
| Queues | roles listed on the queue |
| Workflow and reference-data administration | `SYSTEM_ADMIN` (checked in `WorkflowAdminServiceImpl`/`ReferenceDataServiceImpl`) |
| Superset tokens | `LEGAL_SUPERVISOR`, `EXECUTIVE_DIRECTOR`, `SYSTEM_ADMIN`, `AUDITOR` |
| Metrics | `CAN_ADMIN` |

Denied views return 404 (not 403) so that the existence of a case is not disclosed.

### 11.5 Data protection

* `GET /cases` returns `idValueMasked` (last four characters shown); `GET /cases/{id}` returns the full id value to anyone allowed to view the case.
* Error responses do not contain stack traces or exception messages (`server.error.include-*: never`; the 500 body is a fixed text; the cause is logged with the correlation id).
* The stub gateways log only the last three characters of the id and never the recipient or message body.
* Uploads: type allow-list, magic-byte check, size limit, sanitised file name, random object key, SHA-256 stored. **No virus scanning** and no encryption at rest in the application (depends on the volume).
* Unknown JSON properties in request bodies are **ignored** (`spring.jackson.deserialization.fail-on-unknown-properties: false`), so a misspelt field name is silently dropped rather than rejected.

### 11.6 Known security gaps (documented, not fixed)

1. Document attach does not check that the caller uploaded the document (R8).
2. `GET /ref-data/{type}` is readable by every authenticated user and includes `SETTING` and `NOTIFICATION_TEMPLATE` rows.
3. No rate limiting, no account lock-out beyond Keycloak's own, no TLS in the bundled stack.
4. No audit of read access (viewing a case, downloading a document).
5. Workflow publish has a single approver (maker-checker is not implemented).
6. Any authenticated user with at least one mapped role can upload documents; abandoned `STAGED` documents are never cleaned up (index `ix_cs_document_staged` exists, but no job uses it).

---

## 12. API Consumption Examples

Real request/response pairs run against the sandbox stack are in §3. Values such as host, ids and tokens are placeholders. In the sandbox the base URL is `http://localhost:4200/api/v1` (the UI container proxies `/api/`; the service itself is not published).

### 12.1 Getting a token

Browser clients use the authorization-code flow with PKCE through Keycloak (this is what the Angular UI does). The shipped realm defines `cancellation-ui` (browser) and `cancellation-service` (the service's own client for the Keycloak admin API). **No client is defined for third-party or server-to-server consumers**; one would have to be added. For manual testing of the sandbox only, a client with "direct access grants" enabled can request a token with the password grant (this was enabled temporarily during this work and is disabled in the shipped realm):

```bash
TOKEN=$(curl -s -X POST "$KEYCLOAK/realms/nira/protocol/openid-connect/token" \
  -d grant_type=password -d client_id=cancellation-ui \
  -d username="$USER_NAME" --data-urlencode password="$USER_PASSWORD" | jq -r .access_token)
```

### 12.2 cURL — submit and act

```bash
BASE=http://localhost:4200/api/v1

# upload (repeat per mandatory category)
DOC=$(curl -s -X POST "$BASE/documents" -H "Authorization: Bearer $TOKEN" \
  -F docType='SUBMISSION|SUPPORTING_EVIDENCE' -F file=@evidence.pdf | jq -r .id)

# create
curl -s -X POST "$BASE/cases" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: demo-0001' \
  -d '{"idType":"NIN","idValue":"CM8B075D2451A0","reasonCode":"FRAUD","requestingEntity":"CMI",
       "documentIds":["'"$DOC"'"],"termsAccepted":true}'

# act, using the version read from the detail call
curl -s -X POST "$BASE/cases/CSP-2026-000000001/actions" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"action":"ISSUE_NOTICE","expectedVersion":2,"comment":"Notice issued"}'
```

(The create example above omits the second mandatory document, so it would return 422 `DOCUMENTS_REQUIRED`; see §3.2 for a complete working sequence.)

### 12.3 Postman

Minimal collection (Collection v2.1 format). It was **not imported into Postman** here; its JSON was checked to parse. Set the collection variables `base` and `token`.

```json
{
  "info": {
    "name": "NIRA Cancellation API (illustrative)",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
  },
  "auth": { "type": "bearer", "bearer": [ { "key": "token", "value": "{{token}}", "type": "string" } ] },
  "variable": [
    { "key": "base", "value": "http://localhost:4200/api/v1" },
    { "key": "token", "value": "" }
  ],
  "item": [
    { "name": "Me", "request": { "method": "GET", "url": "{{base}}/me" } },
    { "name": "Search", "request": { "method": "GET", "url": { "raw": "{{base}}/cases?q=CSP-2026-000000001", "host": ["{{base}}"], "path": ["cases"], "query": [ { "key": "q", "value": "CSP-2026-000000001" } ] } } },
    { "name": "Action", "request": {
        "method": "POST",
        "header": [ { "key": "Content-Type", "value": "application/json" } ],
        "url": "{{base}}/cases/CSP-2026-000000001/actions",
        "body": { "mode": "raw", "raw": "{\"action\":\"ISSUE_NOTICE\",\"expectedVersion\":2,\"comment\":\"Notice issued\"}" } } }
  ]
}
```

### 12.4 Java 21 `HttpClient` (no dependencies)

Compiled with JDK 21 (`javac`) during this work; **not run** against a live token. 

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

/** Illustrative client for the cancellation API using only the JDK. Token acquisition is out of scope. */
public class HttpClientExample {
    static final String BASE = System.getenv().getOrDefault("API_BASE", "http://localhost:4200/api/v1");

    public static void main(String[] args) throws Exception {
        String token = System.getenv("ACCESS_TOKEN");          // a valid bearer token for the right role
        HttpClient http = HttpClient.newHttpClient();

        // 1. Search by application id or NIN/AIN
        HttpRequest search = HttpRequest.newBuilder(URI.create(BASE + "/cases?q=CSP-2026-000000001"))
                .header("Authorization", "Bearer " + token)
                .header("Accept", "application/json")
                .GET().build();
        HttpResponse<String> r = http.send(search, HttpResponse.BodyHandlers.ofString());
        System.out.println(r.statusCode() + " " + r.body());

        // 2. Perform an action using the version read from the detail call
        String body = """
            {"action":"ISSUE_NOTICE","expectedVersion":2,"comment":"Notice issued","data":{}}""";
        HttpRequest act = HttpRequest.newBuilder(URI.create(BASE + "/cases/CSP-2026-000000001/actions"))
                .header("Authorization", "Bearer " + token)
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body)).build();
        HttpResponse<String> a = http.send(act, HttpResponse.BodyHandlers.ofString());
        if (a.statusCode() == 409 && a.body().contains("STALE_VERSION")) {
            System.out.println("Reload the case, show the user what changed, then retry with the new version.");
        } else {
            System.out.println(a.statusCode() + " " + a.body());
        }
    }
}
```

### 12.5 Spring `RestClient`

Compiled with `javac` against the service's own class path (Spring 7 / Boot 4.2.0); **not run**.

```java
import java.util.List;
import java.util.Map;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.web.client.RestClient;

/** Illustrative Spring RestClient usage. Requires spring-web on the class path. */
public class RestClientExample {
    record Upload(String id, String docType, String fileName, long sizeBytes) {}
    record Outcome(String applicationId, String status, long version) {}

    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        RestClient api = RestClient.builder()
                .baseUrl(System.getenv().getOrDefault("API_BASE", "http://localhost:4200/api/v1"))
                .defaultHeader("Authorization", "Bearer " + token)
                .build();

        var form = new LinkedMultiValueMap<String, Object>();
        form.add("docType", "SUBMISSION|SUPPORTING_EVIDENCE");
        form.add("file", new FileSystemResource("evidence.pdf"));
        Upload doc = api.post().uri("/documents").contentType(MediaType.MULTIPART_FORM_DATA)
                .body(form).retrieve().body(Upload.class);

        Map<String, Object> req = Map.of(
                "idType", "NIN", "idValue", "CM8B075D2451A0", "reasonCode", "FRAUD",
                "requestingEntity", "CMI", "documentIds", List.of(doc.id()), "termsAccepted", true);
        Outcome out = api.post().uri("/cases").header("Idempotency-Key", "web-2026-12-0001")
                .contentType(MediaType.APPLICATION_JSON).body(req).retrieve().body(Outcome.class);
        System.out.println(out);
    }
}
```

Consumer guidance: send `Idempotency-Key` on create and keep it for retries; always send `expectedVersion` on actions; switch on `status` **and** `code`; treat 409 `STALE_VERSION` as "reload and ask the user"; log the `X-Correlation-Id` response header with any failure report.

---

## 13. Developer Guide

### 13.1 Layout

```
cancellation-service/
  src/main/java/ug/go/nira/cancellation/
    web/         controllers only: bind, authorise via @CurrentActor, call a service, return a DTO
    service/     interfaces; service/impl/ implementations (all business logic, @Transactional)
    repository/  Spring Data repositories (native SQL only for locks, SKIP LOCKED, sequences, partitions)
    domain/      JPA entities
    dto/         request/response records (Dtos.java)
    workflow/    WorkflowDef model, WorkflowValidator, WorkflowJson
    security/    SecurityConfig, ActorResolver, Actor
    integration/ gateways (stubs), user directory
    scheduler/   triggers only
    storage/     ObjectStore + local implementation
    common/      ApiException, ApiExceptionHandler, Json
  src/main/resources/{application.yml, db/migration, workflow/workflow-v1.json}
```

Rules the code follows: no business logic in controllers; each service has an interface and one implementation; persistence goes through Spring Data repositories; `ddl-auto: validate`.

### 13.2 Build and run

```bash
mvn -DskipTests package          # Java 21, Maven
java -jar target/cancellation-service-0.1.0-SNAPSHOT.jar   # needs the environment below
```

Or run the whole stack: `deploy/up.sh` (Linux/macOS) or `deploy\up.ps1` (Windows); the UI is on http://localhost:4200. Credentials are generated into `deploy/.env` (not committed).

### 13.3 Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `DB_URL`, `DB_USER`, `DB_PASSWORD`, `DB_SCHEMA`, `DB_POOL_SIZE` | `jdbc:postgresql://localhost:5432/cancellation`, `cancellation`, *(empty)*, `cancellation`, `20` | Database |
| `OIDC_ISSUER_URI` | *(empty)* | Keycloak realm issuer; required for token validation |
| `CORS_ORIGINS` | `http://localhost:4200` | Allowed browser origins |
| `DIRECTORY_TYPE` | `keycloak` | `keycloak` or `static` |
| `KEYCLOAK_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_CLIENT_ID`, `KEYCLOAK_CLIENT_SECRET` | *(empty)* | Admin-API access for the user directory |
| `INTEGRATION_MODE` | `none` | `stub` is the only mode with adapters; `none` makes the application refuse to start |
| `DOCUMENT_PATH` | `./data/documents` | Object store directory |
| `SUPERSET_URL`, `SUPERSET_USER`, `SUPERSET_PASSWORD`, `SUPERSET_DASHBOARDS` | *(empty)* | Reports |
| `TRACE_SAMPLING` | `0.1` | Sampling probability (no tracing bridge is on the class path, so nothing is exported) |
| `PORT` | `8080` | HTTP port |

Properties without an environment variable: `cancellation.outbox.max-attempts` (8), `cancellation.outbox.poll-millis` (5000), `cancellation.timers.cron` (`0 */5 * * * *`).

### 13.4 Running the tests

```bash
export CS_TEST_DB_URL=jdbc:postgresql://127.0.0.1:5432/cancellation_test \
       CS_TEST_DB_USER=...  CS_TEST_DB_PASSWORD=...
mvn test
```

The integration tests need a PostgreSQL database that the test user can create schemas in. They do not use Testcontainers. The variable names above are those read by the test configuration in this repository; check `WorkflowIT.props` if they change.

### 13.5 Adding or changing behaviour

| Goal | Where |
|---|---|
| New or changed action, status, queue, timer, field, notification event | Workflow definition: copy the active version to a draft, edit, validate, publish (§3.12–3.16). No code change unless a new *kind* of guard, hook, assignee strategy or field type is needed (then `WorkflowValidator`, `ActionServiceImpl`, `OutboxServiceImpl`). |
| New dropdown value or setting | `PUT /admin/ref-data/{type}/{code}` |
| New table or column | New Flyway migration `V4__…sql`; **never edit V1–V3 after they have run anywhere**; update the entity; start-up validation will fail if they disagree. |
| New endpoint | Controller method → service interface → implementation → repository; add a row to §2 of this document and an integration test in `ApiSecurityIT`/`WorkflowIT`. |
| New error | `ApiException.invalid/forbidden/notFound` or a status-specific factory with an upper-case `code`; add it to §5. |
| Real MOSIP/SMS/e-mail adapters | Implement the three interfaces in `Gateways`, add a new `cancellation.integration.mode` value. |

### 13.6 Conventions worth knowing

* Controllers never open transactions; services do. `open-in-view` is off.
* Use `CaseRepository.lockById` before changing a case.
* Add an outbox row in the same transaction as the state change, never call an external system inline.
* Keep log lines free of NIN/AIN values (log the application id instead).


---

## 14. Testing Strategy

### 14.1 What exists

| Suite | Tests | Needs | What it proves |
|---|---|---|---|
| `workflow.WorkflowValidatorTest` | 7 | nothing | The seeded workflow is valid and has the expected shape; unknown status/role/ref type and unreachable statuses are detected; a new review level needs only configuration; a missing template is a warning. |
| `service.WorkflowIT` | 13 | PostgreSQL (`CS_TEST_DB_URL`, `CS_TEST_DB_USER`, `CS_TEST_DB_PASSWORD`) | Intake and auto review; round-robin; second open case rejected; idempotency; validation errors; assignee-only action and stale version; notice path with timer extension and auto-expiry; district review returns to the original officer; escalation and cancellation; reversal with/without re-registration; queue scopes and admin reassign; outbox delivers once; event log append-only; over-long contact fields. |
| `web.ApiSecurityIT` | 5 | PostgreSQL | Health public, API needs a token; token without a role is 403; Keycloak role mapping and role-scoped queues; admin endpoints need the admin role; malformed parameters give 400, not 500. |

Total **25 tests, all passing** at commit `6d20d8a` on the sandbox PostgreSQL. **The integration tests are skipped silently (not failed) when `CS_TEST_DB_URL` is not set**, so a CI job must set it or it will report green without running them.

### 14.2 What is missing

* No contract tests, no OpenAPI to generate them from.
* No performance, load or soak tests; no measured latency or throughput (§15).
* No tests for the real Keycloak directory adapter or the Superset client (not built / not verified).
* No test for document upload size and type limits at the HTTP level, for download authorisation, for `ref-data` or for workflow `publish` through HTTP (they were exercised by hand in the sandbox, §3).
* No browser/UI end-to-end suite committed; the login and queue page were checked once with a headless browser.
* No mutation or coverage measurement.

### 14.3 Recommended layers (recommendation, not implemented)

| Layer | Tooling already on the class path | Focus |
|---|---|---|
| Unit | JUnit 5 | `WorkflowValidator`, field validation, masking |
| Integration | Spring Boot test + PostgreSQL | service rules, locking, unique indexes |
| API | `MockMvc` with `jwt()` | status codes, error shape, role matrix |
| Contract | add springdoc + a contract tool | consumers |
| Load | add Gatling or k6 | create-case, search, queue pages, concurrent actions on one case |

### 14.4 Sample tests

**Existing** (from `ApiSecurityIT`; copied verbatim):

```java
@Test void malformedParametersGive400NotAServerError() throws Exception {
    var admin = jwt().jwt(j -> j.subject("a1").claim("realm_access", Map.of("roles", List.of("CAN_ADMIN")))).authorities(new SimpleGrantedAuthority("ROLE_CAN_ADMIN"));
    mvc.perform(get("/api/v1/queues/REVIEW/cases").param("page", "abc").with(admin)).andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("REQUEST_REJECTED"));
    mvc.perform(get("/api/v1/documents/not-a-uuid/content").with(admin)).andExpect(status().isBadRequest());
    mvc.perform(post("/api/v1/admin/workflow/abc/publish").with(admin)).andExpect(status().isBadRequest());
}
```

**Existing** (from `WorkflowIT`; copied verbatim):

```java
@Test @Order(90)
void overlongContactFieldsAreRejectedAsValidationErrors() {
    String nin = String.format("CM%012d", ++counter);
    var req = new CreateCaseRequest("NIN", nin, null, "MULTIPLE_REGISTRATION", null, "CMI", null,
            "a".repeat(300) + "@example.org", "+256", "700000000", docsFor("SUBMISSION"), true);
    ApiException e = expect(() -> cases.create(SUB, req, null));
    assertEquals("VALIDATION", e.code());
    assertTrue(e.details().stream().anyMatch(d -> d.startsWith("contactEmail:")), e.details().toString());
}
```

**Illustrative, not in the repository and not compiled** — a test for a gap listed in §6.5 / §11.6 (a second user must not be able to attach someone else's staged document). It would fail today; it documents the intended behaviour:

```java
@Test
void staged_document_cannot_be_attached_by_another_user() {
    // upload as user A, then create a case as user B referencing A's document id
    // expected: 422 DOCUMENT_NOT_AVAILABLE   (currently the attach succeeds)
}
```

---

## 15. Non-Functional Requirements

No NFR figures were given in the material available for this document, and **nothing has been measured**: no response times, throughput, memory or capacity numbers exist for this service. The tables separate three different things.

### 15.1 Configured (found in code or configuration)

| Item | Value | Where |
|---|---|---|
| Database pool size / wait | 20 connections / 5 s | `spring.datasource.hikari` |
| Max upload | 10 MB (setting) inside a 12 MB servlet and 12 MB nginx limit | `UPLOAD_MAX_MB`, `spring.servlet.multipart`, nginx |
| Search result cap | 50 rows | `CaseServiceImpl.search` |
| Queue page size | default 20, clamped 1–100 | `QueueServiceImpl` |
| Workflow cache | 5 s | `WorkflowServiceImpl.ACTIVE_TTL_MS` |
| Outbox | poll 5 s, batch 20, 8 attempts, back-off 30 s → 1 h | `cancellation.outbox.*` |
| Timers | cron every 5 min, batch 200, one runner at a time (advisory lock) | `cancellation.timers.cron`, `TimerServiceImpl` |
| Graceful shutdown | 30 s | `spring.lifecycle.timeout-per-shutdown-phase` |
| nginx proxy read timeout | 60 s | UI container configuration |
| Trace sampling | 0.1 (but no exporter is present) | `management.tracing.sampling.probability` |
| Health probes | liveness and readiness enabled | `management.endpoint.health.probes` |

### 15.2 Measured

None.

### 15.3 Recommended (to be agreed with NIRA; not requirements)

| Area | Suggestion |
|---|---|
| Latency | Agree a p95 target for create, search and queue pages and measure it with a load test before go-live. |
| Capacity | Size the DB pool and the number of service replicas from that test; the pool of 20 and the 1000-user Keycloak pool cap are defaults, not tuned values. |
| Availability | At least two replicas behind the gateway require: shared document storage (the local store is single-node), the cached workflow's 5 s staleness to be acceptable, and a managed PostgreSQL with backups. |
| Resilience | Set connect and read timeouts and a retry/circuit-breaker policy on the Keycloak and Superset clients; today they have none. |
| Retention | Decide retention and archiving for `cs_case_event` (monthly partitions allow detaching old months) and for staged-but-never-attached documents. |
| Security | TLS end to end, rate limiting at the gateway, read-access audit, antivirus scan of uploads. |

---

## 16. Logging, Monitoring and Troubleshooting

### 16.1 Logging

* Every request gets `X-Correlation-Id` (taken from the request header or generated) and it is returned in the response and put in the log pattern: `%5p [%X{correlationId:-}]`. Ask users to quote it in support requests.
* `cs_case_event.correlation_id` stores it for every state change, so a case history can be tied to log lines.
* Unhandled exceptions are logged once at ERROR with the stack trace by `ApiExceptionHandler` and returned to the client as 500 `INTERNAL`, "Unexpected error".
* Database integrity violations are logged at WARN, first line only (the detail line holds the NIN/AIN; fixed in commit `6d20d8a`).
* There is **no request/response logging filter** and no access log in the service itself (nginx logs requests).

### 16.2 Metrics (`/actuator/prometheus`, requires `CAN_ADMIN`)

Standard JVM, HTTP server, Hikari and Tomcat metrics, plus:

| Metric | Type | Tags | Meaning |
|---|---|---|---|
| `cancellation.outbox.sent` | counter | `kind` | Outbox rows delivered |
| `cancellation.outbox.failed` | counter | `kind` | Delivery attempts that failed |
| `cancellation.outbox.pending` | gauge | — | Rows PENDING or FAILED (waiting) |
| `cancellation.outbox.dead` | gauge | — | Rows DEAD (gave up) |
| `cancellation.timer.fired` | counter | `stage` | Timer actions executed |
| `cancellation.timer.failed` | counter | `stage` | Timer actions that threw |

The Prometheus scrape needs a token with `CAN_ADMIN`; the bundled stack does not include Prometheus or Grafana. Suggested alerts are in `docs/06-operations.md` (outbox dead > 0, pending growing, timer failures > 0, 5xx rate, pool saturation); thresholds are for NIRA to set.

### 16.3 Troubleshooting

| Symptom | Likely cause | Check |
|---|---|---|
| 401 on every call | Token missing, expired, or issued by another realm | Decode the token; compare `iss` with `OIDC_ISSUER_URI`; check clock skew |
| 403 `No role in this application` | The user has none of the realm roles named in the workflow's `keycloakRole` values | Realm role assignments; `GET /workflow` role list |
| 403 `FORBIDDEN` on an action | Not the assignee, or role not in the action | `GET /cases/{id}` → `header.assignedToId` and `actions[]` with `reason` |
| 404 on a case you know exists | Caller may not view it (404 hides existence) | Use a role with `searchAll`, or the assignee |
| 409 `STALE_VERSION` | Someone else changed the case | Reload, retry with `header.version` |
| 409 `ALREADY_OPEN` | There is an open case for that NIN/AIN | Search by NIN; close or finish the existing case |
| 409 `CONFLICT` | A database constraint other than the open-case index | Service log at WARN, find by `X-Correlation-Id` |
| 422 `DOCUMENTS_REQUIRED` | A mandatory category was not uploaded | `details[]` lists the missing categories; `GET /ref-data/DOC_REQUIREMENT` |
| 422 `DOCUMENT_NOT_AVAILABLE` | Document already used by another case, deleted, or the id is wrong | Upload again (documents are single use) |
| Draft cannot be saved (`INVALID_WORKFLOW`) | Validator errors | `details[]`; run `POST /admin/workflow/validate` first |
| UI blank page | Front-end initialisation failure | Browser console; (the NG0203 error was fixed in the UI repo) |
| No notification sent | No template for the event, no recipient, or integration is a stub | `GET /admin/workflow/validate` warnings; `cs_outbox` rows; `INTEGRATION_MODE` |
| Outbox rows `DEAD` | Adapter failing for 8 attempts | `cs_outbox.last_error`; fix cause; then reset `state='PENDING', attempts=0` by SQL (no API) |
| Timers late | Cron is every 5 min; another instance holds the lock; or the previous run was long | `cancellation.timer.*` metrics |
| Service refuses to start | `INTEGRATION_MODE` not `stub`; missing `OIDC_ISSUER_URI`; Flyway or schema-validation failure | First error in the start-up log |
| Reports return 503 / 500 | `SUPERSET_URL` empty / Superset unreachable | Service log, Superset logs |

---

## 17. Source Traceability

All paths are relative to `cancellation-service/src/main/java/ug/go/nira/cancellation/`. Latest commit checked: `6d20d8a`.

| § | Endpoint | Controller | Service (interface → impl) | Repositories | Tables | Automated test |
|---|---|---|---|---|---|---|
| 3.1 | `GET /me` | `web/CaseController.me` | `ActorResolver` | — | — | `ApiSecurityIT` (role mapping) |
| 3.2 | `POST /cases` | `CaseController.create` | `CaseService` → `CaseServiceImpl.create` | `CaseRepository`, `DocumentRepository`, `RefDataRepository`, `AssignmentCursorRepository`, `CaseEventRepository`, `OutboxRepository` | `cs_case`, `cs_document`, `cs_ref_data`, `cs_assignment_cursor`, `cs_case_event`, `cs_outbox` | `WorkflowIT` (intake, idempotency, validation, duplicate open, length) |
| 3.3 | `GET /cases?q=` | `CaseController.search` | `CaseServiceImpl.search` | `CaseRepository.findByApplicationIdOrIdValue` | `cs_case` | none (live call only) |
| 3.4 | `GET /cases/{applicationId}` | `CaseController.detail` | `CaseServiceImpl.detail`, `ActionServiceImpl.availableActions` | `CaseRepository`, `StageRecordRepository`, `CaseEventRepository`, `DocumentRepository` | `cs_case`, `cs_stage_record`, `cs_case_event`, `cs_document` | none (live call only) |
| 3.5 | `POST /cases/{applicationId}/actions` | `CaseController.act` | `CaseServiceImpl.act`, `ActionService` → `ActionServiceImpl` | as 3.2 plus `StageRecordRepository` | as 3.2 plus `cs_stage_record` | `WorkflowIT` (all workflow paths) |
| 3.6 | `GET /queues` | `CaseController.queues` | `QueueService` → `QueueServiceImpl` | `CaseRepository` | `cs_case` | `ApiSecurityIT` |
| 3.7 | `GET /queues/{code}/cases` | `CaseController.queue` | `QueueServiceImpl.cases` | `CaseRepository` | `cs_case` | `WorkflowIT`, `ApiSecurityIT` (paging error) |
| 3.8 | `POST /documents` | `web/DocumentController.upload` | `DocumentService` → `DocumentServiceImpl.upload` | `DocumentRepository`, `RefDataRepository` | `cs_document`, `cs_ref_data` | none (live call only) |
| 3.9 | `GET /documents/{id}/content` | `DocumentController.download` | `DocumentServiceImpl.download` | `DocumentRepository`, `CaseRepository` | `cs_document` | `ApiSecurityIT` (bad id only) |
| 3.10 | `GET /reports/guest-token` | `web/ReportController.guestToken` | `ReportService` → `ReportServiceImpl` | — | — | none |
| 3.11 | `GET /workflow` | `web/WorkflowController.activeWorkflow` | `WorkflowAdminServiceImpl.activeDefinition`, `WorkflowServiceImpl.active` | `WorkflowConfigRepository` | `cs_workflow_config` | none (live call only) |
| 3.12 | `GET /admin/workflow/versions` | `WorkflowController` | `WorkflowAdminService` → `WorkflowAdminServiceImpl` | `WorkflowConfigRepository` | `cs_workflow_config` | `ApiSecurityIT` (admin only) |
| 3.13 | `POST /admin/workflow/validate` | `WorkflowController` | `WorkflowAdminServiceImpl` → `workflow/WorkflowValidator` | `RefDataRepository` | `cs_ref_data` | `WorkflowValidatorTest` |
| 3.14 | `POST /admin/workflow/drafts` | `WorkflowController` | `WorkflowAdminServiceImpl` | `WorkflowConfigRepository` | `cs_workflow_config` | none (live call only) |
| 3.15 | `POST /admin/workflow/{version}/publish` | `WorkflowController` | `WorkflowAdminServiceImpl` | `WorkflowConfigRepository` | `cs_workflow_config` | `ApiSecurityIT` (bad version only) |
| 3.16 | `POST /admin/workflow/{version}/copy-to-draft` | `WorkflowController` | `WorkflowAdminServiceImpl` | `WorkflowConfigRepository` | `cs_workflow_config` | none (live call only) |
| 3.17 | `GET /ref-data/{type}` | `WorkflowController.refData` | `ReferenceDataService` → `ReferenceDataServiceImpl.list` | `RefDataRepository` | `cs_ref_data` | none (live call only) |
| 3.18 | `PUT /admin/ref-data/{type}/{code}` | `WorkflowController` | `ReferenceDataServiceImpl.upsert` | `RefDataRepository` | `cs_ref_data` | `ApiSecurityIT` (admin only) |
| 3.19 | `/actuator/**` | Spring Boot Actuator, rules in `security/SecurityConfig` | — | — | — | `ApiSecurityIT` |

Background: `scheduler/Schedulers` → `OutboxServiceImpl.deliverBatch` (`WorkflowIT.outboxDeliversHooksAndNotificationsOnce`), `TimerServiceImpl.fireDueTimers` (`WorkflowIT.noticePathGuardsExtensionAndAutoExpiry`).

Other documents in `cancellation-design/docs`: `04-api.md` (short API summary), `03-workflow.md`, `02-data-model.md`, `05-security.md`, `06-operations.md`, `08-traceability.md` (BRD traceability), `09-open-questions.md`, `10-status.md` (what is verified). This document supersedes `04-api.md` for detail; where they differ, the code and this document's examples are the authority.

---

## 18. Versioning and Compatibility

| Topic | Current state |
|---|---|
| API version | URL prefix `/api/v1`. No other version exists and no deprecation mechanism (headers, sunset dates) is implemented. |
| Application version | `0.1.0-SNAPSHOT` (`pom.xml`). No release has been tagged. |
| Specification | **No OpenAPI/Swagger document is generated** (springdoc is not a dependency). This Markdown file and the Excel catalogue are hand-maintained and can drift from the code. |
| Request tolerance | Unknown JSON properties are ignored. Adding an optional request field is therefore backward compatible; a client that misspells a field is not warned. |
| Response evolution | Adding response fields is non-breaking for tolerant clients. Do not rename or remove fields without `/api/v2`. |
| Error contract | Switch on `code`; the set of codes can grow (§5). |
| Workflow versioning | Independent of the API. Each case is pinned to the workflow version it was created under (`cs_case.workflow_version`), so publishing a new version does not change in-flight cases. New cases and the UI use the new active version. |
| Database | Flyway `V1`–`V3`; add `V4+` for changes; never edit applied migrations; schema is validated by Hibernate at start-up. Not tested: rolling upgrade with two service versions on one database. |
| Browser client | The Angular UI (`cancellation-ui`) is deployed with the service and reads `/api/v1`; versions are not negotiated. |

---

## 19. Missing Information, Risks and Recommendations

### 19.1 Information not available to this document

* The BRD and client decisions were not re-read; the `brd` references and "derived / not client-confirmed" labels come from the workflow file. Whether the BRD defines a **separate "cancellation request" entry point** (other than stop-listing) is **open** and was put to the project owner.
* Real MOSIP / ID Repository / IDA / SMS / e-mail interfaces: not specified, not built.
* Non-functional targets (response time, volume, availability, retention): not provided.
* The real terms-and-conditions text and version (`TNC-v0-DUMMY` is a placeholder).
* Production identity-provider settings (realm roles, user attributes `unit`, token lifetime).
* Superset dashboards and their ids.

### 19.2 Behaviour that looks unfinished or risky (found while documenting)

| # | Finding | Impact | Suggested action |
|---|---|---|---|
| 1 | Document attach does not check the uploader (R8) | Low (random UUIDs) | Pass the actor to `attach` and require `uploaded_by = actor` |
| 2 | `UPLOAD_MAX_FILES` is stored but never enforced | A case can carry unlimited documents | Enforce or remove the setting |
| 3 | No timeouts/retry on Keycloak and Superset `RestClient`s; failures become 500 | Slow or hung requests | Configure timeouts; map failures to 502/503 |
| 4 | DEAD outbox rows cannot be re-driven by API | Manual SQL needed | Admin endpoint or job |
| 5 | Workflow publish has no second approver or dry run; unknown JSON keys in a definition are ignored | A wrong definition can stop work | Maker-checker, a replay/dry-run against existing cases, and strict parsing for the admin endpoints |
| 6 | `closed_at` is set only when an action's target status has `terminal=true`, and only `CLEARED` and `REVERSAL_APPROVED` do (`ActionServiceImpl` line 175). A `CANCELLED` case therefore stays "open" and blocks a new stop-listing of the same NIN/AIN (index `uq_cs_case_open_id`). This is probably intended, because reversal continues on the same case, but it was not stated anywhere I could check | Possible business surprise | **Confirm with NIRA** |
| 7 | `GET /ref-data/{type}` exposes settings and templates to every signed-in user | Low | Restrict types or roles |
| 8 | Abandoned `STAGED` documents are never deleted | Storage growth | Clean-up job |
| 9 | Single-node file store | Blocks multi-replica deployment | Shared volume or object-store adapter |
| 10 | Stubs only for ID register, lifecycle hooks and notifications | The service cannot go live without them | Build adapters |
| 11 | No OpenAPI, no rate limiting, no TLS in the stack, no read audit, no tracing exporter | See §11, §15 | As listed there |
| 12 | `CONFLICT` hides the real constraint from the client | Hard to diagnose | Map known constraints to specific codes |
| 13 | Workflow cache can be 5 s stale on other instances after a publish | Short inconsistency in a multi-instance deployment | Acceptable or add cache invalidation |

### 19.3 Fixed during the preparation of this document

| Commit (`cancellation-service`) | Fix |
|---|---|
| `db6d1bf` | Wrong parameter types (page, UUID, version) returned 500 instead of 400 |
| `44583d2` | A missing notification template blocked saving any draft of the seeded workflow; it is now a warning |
| `fedebbc` | Over-long email/phone/comment returned 409 `CONFLICT`; now 422 `VALIDATION` with field names |
| `6d20d8a` | Integrity-violation log line contained the NIN/AIN |

---

## 20. Glossary and References

| Term | Meaning |
|---|---|
| NIN / AIN | National Identification Number / Alien Identification Number |
| NIRA | National Identification and Registration Authority |
| Stop-listing | Flagging an NIN/AIN so that it cannot be used while a cancellation is examined |
| Case | One stop-listing and everything that follows it (`cs_case`) |
| Application id | Business reference of a case, e.g. `CSP-2026-000000001` |
| Action | A configured transition of a case (`ISSUE_NOTICE`, `CANCEL_RECORD`, …) |
| Stage | A period in which something is pending (notice, interview, district review, …), with an optional timer |
| Workflow definition | The JSON that defines roles, statuses, stages, actions, queues; versioned in `cs_workflow_config` |
| Outbox | Table of side effects written in the same transaction as the change and delivered afterwards |
| Idempotency key | Client-chosen value that makes a create call safe to retry |
| Guest token | Short-lived Superset token for an embedded dashboard |
| ProblemDetail | RFC 7807 JSON error format |
| JWT | JSON Web Token issued by Keycloak |
| PKCE | Proof Key for Code Exchange (OAuth2 authorization-code extension) |
| MOSIP | Modular Open Source Identity Platform |
| DDL / DML | Schema statements / data statements |

References (all inside the repositories under GitHub `NagarjunaKuchi`): `cancellation-service` (code, migrations, `workflow-v1.json`), `cancellation-design` (docs, deploy), `cancellation-ui` (Angular client). Standards: RFC 7807 *Problem Details for HTTP APIs*; OAuth 2.0 / OpenID Connect; RFC 9110 for HTTP semantics. No other external sources were used.

---

## 21. Completeness Check Against the Controller Sources

The mappings below were extracted by script from `web/CaseController`, `DocumentController`, `ReportController` and `WorkflowController` (every `@GetMapping`, `@PostMapping`, `@PutMapping`; `@DeleteMapping` and `@PatchMapping` do not occur) and compared with this document.

| # | Method | Path | Controller method | In inventory (§2) | Specification | In traceability (§17) |
|---|---|---|---|---|---|---|
| 1 | GET | `/api/v1/me` | `CaseController.me` | yes | §3.1 | yes |
| 2 | POST | `/api/v1/cases` | `CaseController.create` | yes | §3.2 | yes |
| 3 | GET | `/api/v1/cases` | `CaseController.search` | yes | §3.3 | yes |
| 4 | GET | `/api/v1/cases/{applicationId}` | `CaseController.detail` | yes | §3.4 | yes |
| 5 | POST | `/api/v1/cases/{applicationId}/actions` | `CaseController.act` | yes | §3.5 | yes |
| 6 | GET | `/api/v1/queues` | `CaseController.queues` | yes | §3.6 | yes |
| 7 | GET | `/api/v1/queues/{code}/cases` | `CaseController.queue` | yes | §3.7 | yes |
| 8 | POST | `/api/v1/documents` | `DocumentController.upload` | yes | §3.8 | yes |
| 9 | GET | `/api/v1/documents/{id}/content` | `DocumentController.download` | yes | §3.9 | yes |
| 10 | GET | `/api/v1/reports/guest-token` | `ReportController.guestToken` | yes | §3.10 | yes |
| 11 | GET | `/api/v1/workflow` | `WorkflowController.activeWorkflow` | yes | §3.11 | yes |
| 12 | GET | `/api/v1/admin/workflow/versions` | `WorkflowController.versions` | yes | §3.12 | yes |
| 13 | POST | `/api/v1/admin/workflow/validate` | `WorkflowController.validate` | yes | §3.13 | yes |
| 14 | POST | `/api/v1/admin/workflow/drafts` | `WorkflowController.saveDraft` | yes | §3.14 | yes |
| 15 | POST | `/api/v1/admin/workflow/{version}/publish` | `WorkflowController.publish` | yes | §3.15 | yes |
| 16 | POST | `/api/v1/admin/workflow/{version}/copy-to-draft` | `WorkflowController.copyToDraft` | yes | §3.16 | yes |
| 17 | GET | `/api/v1/ref-data/{type}` | `WorkflowController.refData` | yes | §3.17 | yes |
| 18 | PUT | `/api/v1/admin/ref-data/{type}/{code}` | `WorkflowController.upsertRefData` | yes | §3.18 | yes |

**Result: 18 controller mappings found, 18 documented.** Additional non-controller routes documented: `/actuator/health/**`, `/actuator/info` (public) and `/actuator/prometheus` (§3.19). Also verified: no `@RestController` exists outside these four classes, and `SecurityConfig` denies every other path.


> Update 2026-12-21: Flyway has been removed. Wherever this document says Flyway or `V1`-`V7` migrations, read: the scripts in the service repo's `db_scripts/nira_cancellation` folder, run by hand (see `db_scripts/README.MD`). The database and the schema are both named `cancellation` (fixed in the scripts; `DB_SCHEMA` now defaults to `cancellation`). A new table or column is a change to the object's `ddl/` file with a history line, agreed with the DBA, never an automatic migration.
