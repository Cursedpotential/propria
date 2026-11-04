### D-03 — Matter isolation

**Status: RESOLVED**

Every analytical record and request must carry:

```text
matter_id
access_policy_id
source_access_tier
created_by_service
analysis_generation
```

Server-side authorization must bind the matter before retrieval. A model-supplied `matter_id` is never sufficient authorization.

Default isolation:

- One analytical database may contain multiple matters only if deployed record-access controls and service mediation are proven.
- Agents receive no general Surreal editor credential.
- All agent access goes through a restricted analytical API.
- Cross-matter edges are prohibited unless a separately authorized relationship explicitly permits them.
- Matter leakage terminates the run and records a security event.

If the deployed Surreal version cannot enforce the required isolation, use one database per matter or a service-enforced partition. Do not weaken the requirement to fit the installed version.

