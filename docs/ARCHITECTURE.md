# VULNEX AI  /  Architecture plan

This edition is a private, defensive review workspace. Source inventories describe composition and reproducibility. An existing SARIF report is the source of imported security findings. Website and repository URLs identify scope only. No URL is fetched. No probes, vulnerability discovery, exploitation or bounty submission are supported.

## Service boundaries

1. Next.js serves a Swiss-style public site, authentication and private workspace. Same-origin API requests go to FastAPI. Client-supplied user identifiers never select an account.
2. FastAPI resolves an opaque session, checks project ownership, validates the exact input, records a declaration and rejects missing or unverified program scope. Requests carry an origin check and a non-simple header. There is no general-purpose HTTP client for targets.
3. PostgreSQL holds tenant records and the encrypted, short-lived artifact. The broker receives only identifiers. A separate Celery worker claims queued scans, rechecks scope, decrypts input and streams it to a resource-limited offline parser in a disposable working directory. Never install, execute or extract user code.
4. The parser produces file counts, languages, dependency metadata, reproducibility observations and normalized records from existing reports. Duplicates collapse by stable identity. Imported severity and confidence remain separate. Evidence support does not establish exploitability.
5. Optional provider review receives only bounded classification metadata. A schema constrains its advice. Only a human can record verification, with a written evidence note. Reports are assembled from the selected findings, reviewed and downloaded privately. No external submission path exists.
6. PostgreSQL events back authenticated SSE, history and administration. Terminal states distinguish partial coverage, cancellation, failure and completion. The API checks ownership on every object. Database policies provide a second barrier in PostgreSQL.

## Logical schema

All primary keys are UUIDs. Every private row has an indexed owner. Parent relationships cascade, except for deliberately retained non-identifying configuration. Timestamps are UTC.

    profiles ── sessions, projects ── authorization_records ── scans
    scans ── artifacts, events, tool_runs, findings, reports, ai_usage_records
    findings ── evidence, reviews
    reports ── report_findings ── findings
    reports ── report_exports
    bounty_programs ── policy_versions
    profiles ── audit_logs, notifications

A scan is the queue record. A versioned policy is a single immutable unit of scope, methods, exclusions, expiry and source. A finding carries its current state and remediation. Each change also appends a review. Projects are private to one owner. The schema does not grant organization collaboration rights.

## Delivery checklist

- [x] Foundation, schema, authentication, project and workspace flows
- [x] Offline file inventory and existing SARIF import in a separate worker
- [x] Optional constrained AI review and usage accounting
- [x] Evidence classification, human review and history
- [x] Website and repository evidence references with no network requests
- [x] Default-deny policy directory
- [x] Reviewed disclosure drafts and five export formats
- [x] Isolation, security tests, repeatable local setup, deployment guidance and limitations
