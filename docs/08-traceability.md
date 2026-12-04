# 08 - BRD traceability (workflow level)

_Generated from the `brd` attribute of each action._ The 161-requirement mapping to high-level functions is in `reference/requirements/High_Level_Functionalities_and_Flows.xlsx` (BRD v3.0) and remains the requirements baseline; table, API and screen names inside the older workbooks are superseded by this folder.

| BRD reference | Action | Derived? |
|---|---|---|
| 8.2 | `REVIEW` |  |
| 7.2#1; 8.2; 6.4 s9; 6.5 s9; 6.6 | `ISSUE_NOTICE` |  |
| 7.2#3; 8.2 | `FLAG_INTERVIEW` |  |
| 7.2#4; 7.3.4; 8.2 | `FORWARD_DISTRICT` |  |
| 6.5 s7-8; 8.2 | `SUBMIT_TO_LEGAL` |  |
| 7.2#6; 8.2 | `ESCALATE` |  |
| 7.2#2; 7.3.2 (missing from 8.2) | `CANCEL_ALIEN` | yes - working decision |
| 7.2#5; 7.3.5; 8.2 | `CANCEL_DEFECT` |  |
| 7.2#7; 7.3.7 (missing from 8.2) | `REJECT` | yes - working decision |
| 6.3 s6-8 | `RECORD_NOTICE_SERVICE` |  |
| 6.4 s6-8; UI p23 | `RECORD_INTERVIEW` |  |
| 6.3 s9c; 8.2 | `KEEP_PENDING_NOTICE` |  |
| 6.4 s9c; 8.2 (no extension: BR5) | `KEEP_PENDING_INTERVIEW` |  |
| 6.4 s9b; 8.2 | `CLEAR_FLAG` |  |
| 6.3 s9b; 8.2 | `CLEAR_NOTICE` |  |
| 6.3 s9a; 8.2 | `CANCEL_RECORD` |  |
| 6.3 BR5; 8.2 | `AUTO_EXPIRY_180` |  |
| 6.4 BR6 (working decision AS-07) | `AUTO_EXPIRY_30` | yes - working decision |
| 6.7 s6-10; 8.2 | `REQUEST_REVERSAL` |  |
| 6.7 s11-13; 8.2 | `ED_APPROVE` |  |
| 6.7 s13a; 8.2 | `ED_APPROVE_REREG` |  |
| 6.7 Result 4; 8.2 | `ED_REJECT` |  |
| 6.8 Outcome; 8.2 | `REREG_APPROVED` |  |
| 6.8 (outcome after rejection not defined - CL) | `REREG_REJECTED` | yes - working decision |
| Derived (CL-23 admin) | `ADMIN_REASSIGN` | yes - working decision |

Not workflow actions (covered elsewhere): document rules (reference data `DOC_REQUIREMENT`), notification text (`NOTIFICATION_TEMPLATE`), settings (`SETTING`), search and queues (API), reporting (Superset views), audit (append-only event log).
