# 07 - Reporting (Apache Superset)

**Approach:** Superset (separate deployment) reads PostgreSQL through the `cs_reporting` role, which can only `SELECT` the views `v_case_summary`, `v_stage_activity`, `v_timer_due`, `v_case_events`. Dashboards are embedded in the UI with the Superset embedded SDK; the service issues a guest token (`/reports/guest-token`) using a Superset service account, so the browser never holds Superset credentials.

**Setup steps** (`deploy/sql/reporting-login.sql` creates a login that inherits `cs_reporting`):
1. Create the reporting login and add the database connection in Superset using it.
2. Register datasets on the four views; build dashboards (suggested: cases by status/age, cases by reason, timer deadlines, stage durations, queue workload).
3. Enable embedding on each dashboard; list the embedded ids in `SUPERSET_DASHBOARDS`; set `GUEST_TOKEN_JWT_SECRET`, `FEATURE_FLAGS={"EMBEDDED_SUPERSET": True}` and the CORS/CSP/frame settings in Superset.
4. Give the service account the guest-token permission; set `SUPERSET_URL/USER/PASSWORD` for the service and `reports` in the UI `config.json`.

**Row-level security:** currently every role allowed to view reports sees all rows, so the `rls` list is empty. When a scoped role is added, build its RLS clause in `ReportController`, never in the browser.

**Unverified:** nothing here has run against a live Superset. Verify: guest-token request shape and CSRF handling for your Superset version, embedded SDK version compatibility, SSO between Keycloak and Superset if direct access is wanted, and performance on production volumes. Superset moves fast between versions: pin one.


## Update (2026-12-16): go-live scope
* Scope for go-live is **basic statistics** (how many applications, by status/reason/entity/submitter, interview and notice counts). Individual-level reports are out of scope: dashboards use the `v_rpt_submissions` and `v_rpt_stages` views (migration V6), which have **no NIN/AIN and no application id**.
* Reports are behind a switch: `REPORTS_ENABLED=false` (UI) until the dashboard id is configured.
* Production deployment and runbook: `superset/README.md` in the cancellation-service repo. The CSRF handling of the guest-token call was fixed and checked once against Superset 4.1.2 in the sandbox; this replaces the "unverified" note above for that call only.
* Open: a restricted guest role, SSO from Keycloak (not done; Superset's own admin login remains), and the next set of dashboards.
