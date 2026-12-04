# 03 - Workflow (version 1)

_Generated from `workflow-v1.json`. The live definition is data in `cs_workflow_config`; this is the seeded version._

Rows marked **derived** are working decisions not defined in BRD 8.2 and **not client-confirmed**; see 09-open-questions.

## State diagram

```mermaid
stateDiagram-v2
    [*] --> STOP_LISTED : submit
    STOP_LISTED --> UNDER_REVIEW : REVIEW
    UNDER_REVIEW --> NOTICE_ISSUED : ISSUE_NOTICE
    INTERVIEW_SCHEDULED --> NOTICE_ISSUED : ISSUE_NOTICE
    INTERVIEW_PENDING --> NOTICE_ISSUED : ISSUE_NOTICE
    DISTRICT_REVIEW_COMPLETED --> NOTICE_ISSUED : ISSUE_NOTICE
    ESCALATED --> NOTICE_ISSUED : ISSUE_NOTICE
    UNDER_REVIEW --> INTERVIEW_SCHEDULED : FLAG_INTERVIEW
    DISTRICT_REVIEW_COMPLETED --> INTERVIEW_SCHEDULED : FLAG_INTERVIEW
    ESCALATED --> INTERVIEW_SCHEDULED : FLAG_INTERVIEW
    UNDER_REVIEW --> DISTRICT_REVIEW : FORWARD_DISTRICT
    ESCALATED --> DISTRICT_REVIEW : FORWARD_DISTRICT
    DISTRICT_REVIEW --> DISTRICT_REVIEW_COMPLETED : SUBMIT_TO_LEGAL
    UNDER_REVIEW --> ESCALATED : ESCALATE
    DISTRICT_REVIEW_COMPLETED --> ESCALATED : ESCALATE
    UNDER_REVIEW --> CANCELLED : CANCEL_ALIEN
    ESCALATED --> CANCELLED : CANCEL_ALIEN
    UNDER_REVIEW --> CANCELLED : CANCEL_DEFECT
    ESCALATED --> CANCELLED : CANCEL_DEFECT
    UNDER_REVIEW --> CLEARED : REJECT
    DISTRICT_REVIEW_COMPLETED --> CLEARED : REJECT
    ESCALATED --> CLEARED : REJECT
    NOTICE_ISSUED --> NOTICE_PENDING : KEEP_PENDING_NOTICE
    INTERVIEW_SCHEDULED --> INTERVIEW_PENDING : KEEP_PENDING_INTERVIEW
    INTERVIEW_SCHEDULED --> CLEARED : CLEAR_FLAG
    INTERVIEW_PENDING --> CLEARED : CLEAR_FLAG
    NOTICE_ISSUED --> CLEARED : CLEAR_NOTICE
    NOTICE_PENDING --> CLEARED : CLEAR_NOTICE
    NOTICE_ISSUED --> CANCELLED : CANCEL_RECORD
    NOTICE_PENDING --> CANCELLED : CANCEL_RECORD
    NOTICE_ISSUED --> AUTO_CANCELLED : AUTO_EXPIRY_180
    NOTICE_PENDING --> AUTO_CANCELLED : AUTO_EXPIRY_180
    INTERVIEW_SCHEDULED --> NOTICE_ISSUED : AUTO_EXPIRY_30
    INTERVIEW_PENDING --> NOTICE_ISSUED : AUTO_EXPIRY_30
    CANCELLED --> REVERSAL_PENDING : REQUEST_REVERSAL
    AUTO_CANCELLED --> REVERSAL_PENDING : REQUEST_REVERSAL
    REVERSAL_PENDING --> REVERSAL_APPROVED : ED_APPROVE
    REVERSAL_PENDING --> RE_REGISTRATION_PENDING : ED_APPROVE_REREG
    REVERSAL_PENDING --> REVERSAL_REJECTED : ED_REJECT
    RE_REGISTRATION_PENDING --> REVERSAL_APPROVED : REREG_APPROVED
    CLEARED --> [*]
    REVERSAL_APPROVED --> [*]
```

## Statuses

| Code | Label | Closes case | Description |
|---|---|---|---|
| `STOP_LISTED` | Stop-Listed |  | Initial stop-listing has been submitted. |
| `UNDER_REVIEW` | Under Review |  | Awaiting 1st-level review. |
| `INTERVIEW_SCHEDULED` | Interview Scheduled |  | Flagged / scheduled for interview. |
| `INTERVIEW_PENDING` | Interview Pending |  | Interview case kept pending. |
| `NOTICE_ISSUED` | Notice Issued |  | Notice of Intention to Cancel is active. |
| `NOTICE_PENDING` | Notice Pending |  | Notice kept pending (+60 days, once). |
| `DISTRICT_REVIEW` | District Review |  | Case is with the District Office. |
| `DISTRICT_REVIEW_COMPLETED` | District Review Completed |  | District submitted its outcome; awaiting Legal Officer. |
| `ESCALATED` | Escalated |  | Escalated to the Legal Office Supervisor. |
| `CLEARED` | Cleared | yes | Concern resolved, notice cleared or application rejected. NIN/AIN not deactivated. |
| `CANCELLED` | Cancelled |  | NIN/AIN has been deactivated. |
| `AUTO_CANCELLED` | Automatically Cancelled |  | System cancelled after the configured period. |
| `REVERSAL_PENDING` | Reversal Pending |  | Reversal request awaiting Executive Director decision. |
| `REVERSAL_APPROVED` | Reversal Approved | yes | Cancellation reversed and NIN/AIN reactivated. |
| `REVERSAL_REJECTED` | Reversal Rejected |  | Reversal rejected; NIN/AIN remains inactive. |
| `RE_REGISTRATION_PENDING` | Re-registration Pending |  | Reversal approved; re-registration required, reactivation on hold. |

## Roles

| Logical role | Keycloak role (assumed) | Sees all cases |
|---|---|---|
| `LEGAL_OFFICER` | `CAN_LEGAL_OFFICER` | yes |
| `LEGAL_SUPERVISOR` | `CAN_LEGAL_SUPERVISOR` | yes |
| `DISTRICT_OFFICER` | `CAN_DISTRICT_OFFICER` | no |
| `EXECUTIVE_DIRECTOR` | `CAN_EXECUTIVE_DIRECTOR` | yes |
| `STOPLIST_SUBMITTER` | `CAN_STOPLIST_SUBMITTER` | no |
| `SYSTEM_ADMIN` | `CAN_ADMIN` | yes |
| `AUDITOR` | `CAN_AUDITOR` | yes |

Keycloak role names are **assumptions** to be confirmed with NIRA.

## Intake

Roles `STOPLIST_SUBMITTER, LEGAL_OFFICER` submit. Initial status `STOP_LISTED`, then system action `REVIEW`; assignment: `ROUND_ROBIN` over `LEGAL_OFFICER` excluding the reporter. Hooks: SET_STOPLISTED, SEND_STATUS_MA. Notification: `STOP_LIST_SUBMITTED`.

## Stages and timers

| Stage | Timer | On expiry | Extension |
|---|---|---|---|
| `NOTICE` | 180 days | `AUTO_EXPIRY_180` | +60 days, max 1 time(s) |
| `INTERVIEW` | 30 days | `AUTO_EXPIRY_30` | none |
| `DISTRICT_REVIEW` |  |  |  |
| `ESCALATION` |  |  |  |
| `REVERSAL` |  |  |  |
| `REJECTION` |  |  |  |
| `CANCELLATION` |  |  |  |

## Actions

| Action | From | To | Roles | Assignee after | Fields | Guards / rules | Hooks / notify | BRD |
|---|---|---|---|---|---|---|---|---|
| `REVIEW` _(system)_ | STOP_LISTED | UNDER_REVIEW | SYSTEM | KEEP |  |  |  | 8.2 |
| `ISSUE_NOTICE` | UNDER_REVIEW, INTERVIEW_SCHEDULED, INTERVIEW_PENDING, DISTRICT_REVIEW_COMPLETED, ESCALATED | NOTICE_ISSUED | LEGAL_OFFICER, LEGAL_SUPERVISOR | LEGAL_OWNER | , comment | guard: Record the interview outcome before choosing an action; opens NOTICE; closes INTERVIEW, ESCALATION | notify NOTICE_ISSUED | 7.2#1; 8.2; 6.4 s9; 6.5 s9; 6.6 |
| `FLAG_INTERVIEW` | UNDER_REVIEW, DISTRICT_REVIEW_COMPLETED, ESCALATED | INTERVIEW_SCHEDULED | LEGAL_OFFICER, LEGAL_SUPERVISOR | LEGAL_OWNER | interviewReason*, interviewDate, venue, comment | opens INTERVIEW; closes ESCALATION | notify INTERVIEW_SCHEDULED | 7.2#3; 8.2 |
| `FORWARD_DISTRICT` | UNDER_REVIEW, ESCALATED | DISTRICT_REVIEW | LEGAL_OFFICER, LEGAL_SUPERVISOR | ROUND_ROBIN:DISTRICT_OFFICER | unitCode*, comment | opens DISTRICT_REVIEW; closes ESCALATION |  | 7.2#4; 7.3.4; 8.2 |
| `SUBMIT_TO_LEGAL` | DISTRICT_REVIEW | DISTRICT_REVIEW_COMPLETED | DISTRICT_OFFICER | LEGAL_OWNER | , comment* | documents: DISTRICT; closes DISTRICT_REVIEW |  | 6.5 s7-8; 8.2 |
| `ESCALATE` | UNDER_REVIEW, DISTRICT_REVIEW_COMPLETED | ESCALATED | LEGAL_OFFICER | ROUND_ROBIN:LEGAL_SUPERVISOR | escalationReason*, comment | opens ESCALATION |  | 7.2#6; 8.2 |
| `CANCEL_ALIEN` **derived** | UNDER_REVIEW, ESCALATED | CANCELLED | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | cancelReason*, cardSurrender*, comment | guard: Only AIN (alien) records can use this action; closes ESCALATION | DEACTIVATE_ID, notify CANCELLATION_APPROVED | 7.2#2; 7.3.2 (missing from 8.2) |
| `CANCEL_DEFECT` | UNDER_REVIEW, ESCALATED | CANCELLED | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | defectReason*, cardSurrender*, comment | closes ESCALATION | DEACTIVATE_ID, notify CANCELLATION_APPROVED | 7.2#5; 7.3.5; 8.2 |
| `REJECT` **derived** | UNDER_REVIEW, DISTRICT_REVIEW_COMPLETED, ESCALATED | CLEARED | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | rejectionReason*, comment | closes ESCALATION | notify CANCELLATION_REJECTED | 7.2#7; 7.3.7 (missing from 8.2) |
| `RECORD_NOTICE_SERVICE` | NOTICE_ISSUED, NOTICE_PENDING | (same) | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | served*, publicationName, publicationDate, pageNumber | documents when served=false |  | 6.3 s6-8 |
| `RECORD_INTERVIEW` | INTERVIEW_SCHEDULED, INTERVIEW_PENDING | (same) | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | appeared*, interviewDate*, notes* | documents: INTERVIEW |  | 6.4 s6-8; UI p23 |
| `KEEP_PENDING_NOTICE` | NOTICE_ISSUED | NOTICE_PENDING | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | , comment | guard: Record whether the notice has been served before choosing an action; extends NOTICE timer |  | 6.3 s9c; 8.2 |
| `KEEP_PENDING_INTERVIEW` | INTERVIEW_SCHEDULED | INTERVIEW_PENDING | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | , comment | guard: Record the interview outcome before choosing an action |  | 6.4 s9c; 8.2 (no extension: BR5) |
| `CLEAR_FLAG` | INTERVIEW_SCHEDULED, INTERVIEW_PENDING | CLEARED | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | , comment | guard: Record the interview outcome before choosing an action; closes INTERVIEW | notify CANCELLATION_REJECTED | 6.4 s9b; 8.2 |
| `CLEAR_NOTICE` | NOTICE_ISSUED, NOTICE_PENDING | CLEARED | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | , comment | guard: Record whether the notice has been served before choosing an action; closes NOTICE | notify CANCELLATION_REJECTED | 6.3 s9b; 8.2 |
| `CANCEL_RECORD` | NOTICE_ISSUED, NOTICE_PENDING | CANCELLED | LEGAL_OFFICER, LEGAL_SUPERVISOR | KEEP | , comment | guard: Record whether the notice has been served before choosing an action; closes NOTICE | DEACTIVATE_ID, notify CANCELLATION_APPROVED | 6.3 s9a; 8.2 |
| `AUTO_EXPIRY_180` _(system)_ | NOTICE_ISSUED, NOTICE_PENDING | AUTO_CANCELLED | SYSTEM | KEEP |  | closes NOTICE | DEACTIVATE_ID, notify AUTO_CANCELLED | 6.3 BR5; 8.2 |
| `AUTO_EXPIRY_30` **derived** _(system)_ | INTERVIEW_SCHEDULED, INTERVIEW_PENDING | NOTICE_ISSUED | SYSTEM | LEGAL_OWNER |  | opens NOTICE; closes INTERVIEW | notify NOTICE_ISSUED | 6.4 BR6 (working decision AS-07) |
| `REQUEST_REVERSAL` | CANCELLED, AUTO_CANCELLED | REVERSAL_PENDING | LEGAL_OFFICER | ROUND_ROBIN:EXECUTIVE_DIRECTOR | reversalReason*, reRegistrationRequired*, comment* | documents: REVERSAL; opens REVERSAL | notify REVERSAL_SUBMITTED | 6.7 s6-10; 8.2 |
| `ED_APPROVE` | REVERSAL_PENDING | REVERSAL_APPROVED | EXECUTIVE_DIRECTOR | KEEP | , comment | guard: Re-registration is required for this request - use 'Approve with re-registration'; closes REVERSAL | REACTIVATE_ID, notify REVERSAL_APPROVED | 6.7 s11-13; 8.2 |
| `ED_APPROVE_REREG` | REVERSAL_PENDING | RE_REGISTRATION_PENDING | EXECUTIVE_DIRECTOR | KEEP | , comment | guard: Re-registration was not requested for this reversal; closes REVERSAL | notify REVERSAL_APPROVED | 6.7 s13a; 8.2 |
| `ED_REJECT` | REVERSAL_PENDING | REVERSAL_REJECTED | EXECUTIVE_DIRECTOR | KEEP | , comment* | closes REVERSAL | notify REVERSAL_REJECTED | 6.7 Result 4; 8.2 |
| `REREG_APPROVED` _(system)_ | RE_REGISTRATION_PENDING | REVERSAL_APPROVED | SYSTEM | KEEP |  |  | REACTIVATE_ID, notify REREG_APPROVED | 6.8 Outcome; 8.2 |
| `REREG_REJECTED` **derived** _(system)_ | RE_REGISTRATION_PENDING | (same) | SYSTEM | KEEP |  |  | notify REREG_REJECTED | 6.8 (outcome after rejection not defined - CL) |
| `ADMIN_REASSIGN` **derived** | * | (same) | SYSTEM_ADMIN | REASSIGN | assigneeId*, comment* |  |  | Derived (CL-23 admin) |

`*` = required.

## Queues

| Queue | Statuses | Roles | Scope |
|---|---|---|---|
| `REVIEW` Applications for Review | UNDER_REVIEW, DISTRICT_REVIEW_COMPLETED | LEGAL_OFFICER | ASSIGNED |
| `INTERVIEW` Flagged for Interview | INTERVIEW_SCHEDULED, INTERVIEW_PENDING | LEGAL_OFFICER | ASSIGNED |
| `NOTICE` Notice Sent to Cancel | NOTICE_ISSUED, NOTICE_PENDING | LEGAL_OFFICER | ASSIGNED |
| `DISTRICT` Sent to District | DISTRICT_REVIEW | DISTRICT_OFFICER | ASSIGNED |
| `DISTRICT_REFERRED` My district referrals | DISTRICT_REVIEW | LEGAL_OFFICER | OWNED |
| `ESCALATED` Escalated Applications | ESCALATED | LEGAL_SUPERVISOR | ASSIGNED |
| `REVERSAL_ELIGIBLE` Cancelled records (reversal) | CANCELLED, AUTO_CANCELLED | LEGAL_OFFICER | ALL |
| `REVERSAL_DECISION` Reversal requests | REVERSAL_PENDING | EXECUTIVE_DIRECTOR | ASSIGNED |
| `REVERSAL_TRACK` Reversal tracking | REVERSAL_PENDING, RE_REGISTRATION_PENDING, REVERSAL_APPROVED, REVERSAL_REJECTED | LEGAL_OFFICER, EXECUTIVE_DIRECTOR | ALL |
| `ALL` All cases | all | SYSTEM_ADMIN, AUDITOR, LEGAL_SUPERVISOR | ALL |
| `SUBMITTED` My submissions | all | STOPLIST_SUBMITTER, LEGAL_OFFICER | REPORTER |

## Changing the workflow

Add a review level (for example a Taluk officer) with config only: a role, a status, a stage (`unitType` set), a forward action that opens the stage and assigns by `ROUND_ROBIN` on the new role, and a return action that closes the stage and assigns `LEGAL_OWNER`. The validator checks reachability, dead ends, roles, reference types, hooks and templates before a draft can be published. `WorkflowValidatorTest.newReviewLevelNeedsOnlyConfig` demonstrates this. Reference data (units, reasons, document requirements, templates) is edited through the admin API. Running cases keep the version they started on.
