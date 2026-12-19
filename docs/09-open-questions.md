# 09 - Assumptions and open questions

Working decisions below were taken to keep moving. **None is client-confirmed.** They are marked in the data (`derived` in the workflow, `DUMMY` in reference data) so they cannot pass for requirements.

## Workflow items not in BRD 8.2 (action marked `derived`)
| Item | What was assumed | Why | To confirm |
|---|---|---|---|
| `CANCEL_ALIEN` | AIN-only cancellation action exists | BRD 7.2/7.3.2 describes it, 8.2 omits it | transition and roles |
| `REJECT` | Legal Officer / Supervisor can reject straight to Cleared | BRD 7.2 #7 | transition and roles |
| `AUTO_EXPIRY_30` | when the 30-day interview window lapses the case moves to Notice | BRD 6.4 BR6 does not say what happens | outcome |
| `REREG_REJECTED` | status stays Re-registration Pending | BRD 6.8 does not define it | outcome |
| `ADMIN_REASSIGN` | administrator can reassign any case | operational need | whether allowed |
| `DISTRICT_REVIEW_COMPLETED` | explicit status between district submission and the Legal Officer | appears in 8.2 only | name and use |

## Open questions
1. Retention rule for events and documents (7 years is a placeholder) and legal-hold needs.
2. District review: may a case go to district more than once? (nothing prevents it now).
3. After `REVERSAL_REJECTED`, may another reversal be requested? (the case is not closed today.)
4. Real endpoints, authentication and payloads for MOSIP / ID Repository / IDA calls (stop-list, deactivate, reactivate, status push to MA), and whether a service-account token is accepted.
5. Keycloak: role names (`CAN_*` are assumed), whether users carry a `unit` attribute for district pools, and the service account's rights.
6. NIN/AIN formats (only length and non-blank are validated) and what the national register returns for date of birth.
7. Applicant name for notification templates: the BRD templates use `[Name]`; the case holds no applicant name, so "Applicant" is substituted. Where should the name come from?
8. Notification gateway (SMS/e-mail provider) and the real template wording and sender.
9. Reasons, requesting entities, districts (`UNIT`) and country codes are dummy or BRD-derived lists to be replaced by NIRA's master data.
10. Document rules: allowed types and size (pdf/jpg/png, 10 MB are working decisions); whether previously attached documents may satisfy a later requirement (today the required documents must be uploaded with the action).
11. Performance targets (users, cases per day, response times) are not in the BRD; capacity numbers are not claimed.
12. Accessibility standard to meet (WCAG level) and languages.

## BRD gap review (2026-12-18) - working decisions, not client-confirmed

| Topic | What we built | BRD reference | Needs from client / NIRA |
|---|---|---|---|
| No active officer | The case is saved and stays unassigned in the needed role (Legal Officer, Supervisor, District Officer, Executive Director); a job runs every minute (`cancellation.assignment.pickup-millis`) and gives waiting cases to the next active officer by round-robin. An administrator can also reassign by hand | 7.1 rules 5 and 7 | Whether a notification should go to supervisors/admins while a case waits; a queue for unassigned cases (not built) |
| District return | The case returns to the person who sent it to the district (Legal Officer or Supervisor), remembered in the case attributes | 7.3.4 point 6 and note | Confirmation of this reading |
| Owner | Whoever receives a case as Legal Officer becomes its owner, so an administrator's reassignment moves the owner; when the former officer is no longer active the case goes to the next active officer | 7.3.4 note, 7.1 rule 5 | Confirmation |
| Cleared cases | A cleared case (Reject, Clear Interview Flag, Clear Notice) sends a `CLEAR_STOPLIST` request to the ID system through the lifecycle port. Only a log-only stub exists | 6.1 result 2, 6.2 rule 7, 6.3 and 6.4 step 9b | The real IDA/NSIS call, its authentication and payload |

## NIRA ID Repository adapters (2026-12-18) - working decisions, not client-confirmed

| Topic | What we built | Needs from NIRA |
|---|---|---|
| Login | POST client id, secret key, app id to `/v1/authmanager/authenticate/clientidsecretkey`; the `Authorization` cookie is kept and sent back as a cookie; one new login on 401/403 | Confirmation that the service account may call identity read and update; the production host |
| Validate / details | `GET /idrepository/v1/identity/idvid/<nin lower case>%40nin?type=all&idType=handle` (`&includeHistory=true` for details). "No record" (HTTP 404 or error code `IDR-IDC-007`) means not found | Sample received 2026-12-19: attribute names and date format now follow it (dates read as dd/MM/yyyy - `01/01/1996` cannot prove the order, please confirm). Still open: the status word of an active identity (ACTIVATED assumed; the sample was DEACTIVATED), how a deceased person shows, the handle and pattern for an AIN, the shape of `includeHistory=true` (only the schema was supplied), and whether a DEACTIVATED NIN may be stop-listed (today it passes validation) |
| Deactivate | Reads the identity, skips when already deactivated, else `PATCH /idrepository/v1/identity/` with status DEACTIVATED, the uin and IDSchemaVersion read from the identity, and the case's application id as `registrationId` | What `registrationId` must hold (sample: a numeric string); the update answered `status: DEACTIVATED` at once in the sample |
| Stop-list set / clear, re-activate, status push | No API supplied. They fail (outbox retries, then dead-letters) unless `NSIS_UNSUPPORTED=skip` | The APIs, or the decision that these are not sent to NIRA |
