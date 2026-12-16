# Kubernetes

The starter manifest that used to be here was never validated and is superseded by Helm charts that live with each service:

| Component | Where |
|---|---|
| cancellation-service | `cancellation-service` repo, `helm/cancellation-service` |
| cancellation-ui | `cancellation-ui` repo, `helm/cancellation-ui` |
| Keycloak | `cancellation-service` repo, `keycloak/` (Dockerfile + `keycloak/helm/nira-keycloak`) |

PostgreSQL and Superset are external prerequisites and have no chart here. Images go to `ghcr.io/nagarjunakuchi/*` from each repo's `images.yml` workflow (registry and hostnames are placeholders). Nothing here has been installed on a cluster.
