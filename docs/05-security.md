# 05 - Security

What is implemented (and covered by `ApiSecurityIT` where noted):

* **Authentication:** OAuth2 resource server validating Keycloak JWTs; UI uses authorization-code + PKCE with tokens in memory only. Everything outside `/api/**` and health is denied; actuator metrics need the admin role (tested).
* **Authorisation:** Keycloak realm roles map to logical roles through the workflow (`keycloakRole`). Action rights come from the definition (`roles`), plus "assigned to you" unless the action says otherwise; both enforced server-side in `ActionServiceImpl`. Case visibility: roles with `searchAll`, or assignee/reporter/owner; others get 404, not 403, so existence is not revealed. Admin endpoints need the administrator role (tested).
* **Input:** every action's fields are validated against the definition (types, required, conditional required, reference values, length); unknown fields are rejected. Uploads: type allow-list, size limit, content signature check, random object keys, `nosniff` and attachment download.
* **Integrity:** append-only event log enforced by trigger; optimistic locking; one open case per ID by constraint; idempotency keys.
* **Data exposure:** list endpoints mask NIN/AIN; reporting views carry no NIN/AIN, contact data or comments; error responses carry no stack traces or SQL.
* **Transport and headers:** TLS is terminated outside the service (ingress). Responses set `nosniff`, frame deny, no-referrer; the UI's nginx adds a CSP (origins to be filled in).
* **Secrets:** read from environment/secret store; none in the repos.
* **Dependencies:** CI runs `npm audit`; OWASP dependency-check is configured as advisory in the service CI.

Not done / needs the client or a specialist: penetration test, threat model review, formal accessibility audit, data-protection impact assessment, retention/archival policy, Keycloak realm hardening and the exact role and attribute names, the Keycloak service account permissions, whether MOSIP accepts a service-account token for ID-lifecycle calls (the MVS reference used an admin-password flow, which this design deliberately does not copy).
