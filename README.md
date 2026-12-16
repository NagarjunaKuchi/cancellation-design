# NIRA Cancellation Services - design

Design and operations documents for the NIRA NSIS Cancellation Services portal (NIN/AIN stop-listing and cancellation).

| Repo | Contents |
|---|---|
| [cancellation-service](https://github.com/NagarjunaKuchi/cancellation-service) | Java 21 / Spring Boot 4.2 service, Flyway migrations, workflow definition, tests |
| [cancellation-ui](https://github.com/NagarjunaKuchi/cancellation-ui) | Angular 22 UI |
| this repo | design docs, deployment files, doc generators |

## Run everything with one command

**Windows:** install Docker Desktop (WSL2 backend) and Git, then in PowerShell run `cd deploy; powershell -ExecutionPolicy Bypass -File .\up.ps1` (the bypass avoids the default "running scripts is disabled" error) (stop with `.\down.ps1`, `-Purge` deletes data). Git Bash or WSL2 with `./up.sh` also works. If you cloned this repo before `.gitattributes` was added, run `git add --renormalize .` or re-clone, otherwise the mounted `.sh` files keep CRLF endings and the database and reporting init steps fail. **Not yet run on Windows** - written from the Linux-tested `up.sh`; report any failure.


Requires Docker with Compose v2 and git.

```bash
cd deploy && ./up.sh      # first run: generates secrets in .env, fetches the two repos, builds, starts, waits until healthy
./down.sh                 # stop;  ./down.sh --purge  also deletes the data
```

Starts PostgreSQL, Keycloak (realm `nira`, application roles and eight demo users imported), MinIO (documents, encrypted server-side), a dev notifier (records SMS / e-mail instead of sending), Apache Superset with the "Cancellation - Overview" dashboard created automatically, the service and the UI (Reports menu on); prints the URLs and the generated passwords. This is a **demo / evaluation stack**: Keycloak in dev mode over HTTP, ID-system calls are log-only stubs, MinIO is a single node with a key kept in `.env`. The MinIO image has not been started by the author (it could not be pulled in the sandbox); see [06 Operations](docs/06-operations.md#one-command-stack).

## Documents

| # | Document | Source |
|---|---|---|
| 01 | [Architecture](docs/01-architecture.md) | written |
| 02 | [Data model](docs/02-data-model.md) | generated from the migrations |
| 03 | [Workflow](docs/03-workflow.md) | generated from `workflow-v1.json` |
| 04 | [API](docs/04-api.md) | written from the controllers |
| 05 | [Security](docs/05-security.md) | written |
| 06 | [Operations](docs/06-operations.md) | written |
| 07 | [Reporting (Superset)](docs/07-reporting.md) | written |
| 08 | [BRD traceability](docs/08-traceability.md) | generated |
| 09 | [Assumptions and open questions](docs/09-open-questions.md) | written |
| 10 | [Status and remaining work](docs/10-status.md) | written |
| 11 | [Technical API development document](docs/11-technical-api-documentation.md) | written; examples run against the sandbox stack |

`reference/requirements/` holds the BRD analysis workbooks. `deploy/` holds compose, Kubernetes and SQL files. `tools/` regenerates the generated documents: `python3 tools/gen_docs.py <service_repo> <this_repo> <psql args>`.

## Design in one paragraph

A case is one row (`cs_case`) with a status. Every step a case goes through is a row in `cs_stage_record` with a generic `stage_code` and JSON data; every change is an append-only row in `cs_case_event`. What statuses, stages, actions, roles, timers and queues exist is **data** (`cs_workflow_config`, versioned and validated before publishing), executed by one generic engine. Adding a review level such as a Taluk officer is configuration, not a new table or release.
