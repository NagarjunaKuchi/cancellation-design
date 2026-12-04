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
