# Superset (reporting)

Statistics only. Dashboards read the `v_rpt_*` views through the read-only `superset_ro` login. Those views contain **no NIN/AIN and no application id**: counts and breakdowns, never individual applications.

| File | Purpose |
|---|---|
| `Dockerfile` | Superset + PostgreSQL driver. Production tag e.g. `ghcr.io/nagarjunakuchi/nira-superset:4.1.2-1` (built by `.github/workflows/superset-image.yml`). |
| `superset_config.py` | Config for the Docker Compose demo only. |
| `helm/values-production.yaml` | Values for the **official Apache Superset chart 0.14.3** (Superset 4.1.2). Production config is in `configOverrides`. |
| `provision_dashboards.py` | Creates the "Cancellation - Overview" dashboard (11 charts) through Superset's API, enables embedding, prints `EMBEDDED_ID=...`. Safe to re-run. |

## Switch (default off)
Reports are off until you turn them on:
1. Run `provision_dashboards.py` (needs `SS`, `PW`, `EMBED_DOMAINS` = portal origin) and note the `EMBEDDED_ID`.
2. Service: `config.reports.supersetUrl`, `config.reports.dashboards=<EMBEDDED_ID>`; secret keys `SUPERSET_USER`, `SUPERSET_PASSWORD`.
3. UI: `config.reportsEnabled=true`, `config.reportDashboards='[{"id":"<EMBEDDED_ID>","label":"Overview"}]'`, `config.supersetPublicUrl`.
Set `reportsEnabled=false` to hide the Reports menu again.

Who can open Reports: LEGAL_SUPERVISOR, EXECUTIVE_DIRECTOR, SYSTEM_ADMIN, AUDITOR.

## Dashboard contents (v1)
Total and open applications; NIN vs AIN; submitted per day; by status; by reason; by requesting entity; by submitter (staff name); stages by type; interview and notice outcomes; average days per stage. More can be added in Superset on the same datasets.

## Validated / not validated
Validated in the sandbox (Superset 4.1.2, Docker Compose): all charts render with data; dashboard embedded in the portal Reports page; guest-token request works (CSRF fixed). `helm template` of the production values with chart 0.14.3 renders.
Not validated: install on a cluster, the Talisman/CSP and cross-site cookie settings in `values-production.yaml` behind real TLS, the Redis sub-chart image availability, and performance on production volumes. `GUEST_ROLE_NAME` is still `Gamma` (can see all datasets in the reporting database): restrict it before go-live.
