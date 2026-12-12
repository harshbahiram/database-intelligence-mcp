# Database Intelligence MCP — Production Hardening Specification

**Baseline:** v1.0.0, commit `92cbd2152854e5db2569f7548d6d6f5b5545e410`  
**Proposed release:** v1.1.0 (subject to compatibility review)  
**Repository:** https://github.com/harshbahiram/database-intelligence-mcp  
**Workspace:** `D:\database-intelligence-mcp`  
**Source:** Codex audit and code review dated 10 December 2026. This specification is a remediation plan, not an independent verification of that audit.

## 1. Mission and operating contract

Implement the entire remediation roadmap, Phases 11–15, in order. Act as a senior Python, PostgreSQL, MCP and DevSecOps engineer. Prefer small, readable changes using existing libraries. Preserve the 28 tools, five fixed resources, two templates and ten prompts unless a documented compatibility decision requires otherwise. Preserve existing successful unique-column query output and read-only security boundaries. Do not rewrite the application wholesale.

Before starting, inspect the actual checkout, AGENTS.md if present, pyproject.toml, uv.lock, CI, Docker files, tests and audit report. Reconcile differences from the audited commit; do not revert newer user work. Record actual versions, branch, remote and worktree status. Do not overwrite untracked audit files. Do not print secrets or dump production data. Use PowerShell commands when giving local instructions; create new files/folders before populating them. Never run destructive tests on the user's configured database. Do not use paid services or send source/data to external services without approval.

### Execution workflow for every feature

1. Inspect affected implementation and contracts; reproduce the defect safely when feasible.
2. Write meaningful regression tests, demonstrate failure on the old implementation when possible.
3. Implement the smallest complete fix; update relevant docs and configuration examples.
4. Run targeted tests, then full regression suite on an isolated database, Ruff lint/format and dependency checks. Maintain at least 98% combined coverage; do not weaken assertions or hide failures. Run both Python 3.12 and 3.13 in CI.
5. Review `git diff`, ensure no secrets, generated artifacts or unrelated edits are staged. Commit only the completed tested feature and push to the agreed development branch. Do not force push, rewrite history, bypass protection or move v1.0.0. If credentials, network, approval or CI prevent pushing, report the blocker and retain the local commit.
6. Record feature ID, files changed, tests and actual counts, commit SHA, push/CI status, remaining risks in a local remediation log. Continue independent work when safe; stop for decisions that affect security policy, compatibility or external settings.

Suggested preflight (inspect before executing):

```powershell
Set-Location D:\database-intelligence-mcp
git status --short
git branch --show-current
git log -1 --oneline
git remote -v
python --version
docker version
```

Do not print environment variables or remote credentials. Do not run the existing full integration suite until Feature 11.1 is complete. Use the repository's actual virtual environment and test entry point. Suggested commit messages below are examples, not mandatory artificial commits.

## 2. Baseline and traceability

Audit reported 1,343 passing tests on both Python versions, 99.19% combined coverage, Ruff passing, 145 mypy diagnostics, and no confirmed critical application vulnerability. Image scanner reported 56 Debian and five Python High advisory matches (not necessarily distinct or exploitable). OSV frozen dependency scans reported zero known vulnerabilities; inventories differ. Public branch protection was absent; private GitHub security settings were not verified by the audit. User subsequently reported dependency graph, Dependabot alerts/updates, code scanning and secret scanning disabled, push protection enabled; recheck before changes.

| ID | Finding | Feature |
|---|---|---|
| H01 | Runtime image advisory matches | 11.9, 14.4, 14.8 |
| H02 | Unbounded response bytes | 11.8 |
| H03 | Missing effective role verification | 11.4 |
| M01 | SQL object resolution policy gap | 11.5 |
| M02 | Restricted constraint metadata | 11.6 |
| M03 | Inconsistent error boundaries | 11.7 |
| M04 | Separate pools and blocking dispatch | 12.1–12.2 |
| M05 | Duplicate SQL labels lose values | 11.2 |
| M06 | Limits applied after work; repeated scans | 12.5–12.8 |
| M07 | Broken dependency floors/stale lock | 13.1–13.2 |
| M08 | Unprotected branches/mutable CI inputs | 14.7–14.10 |
| M09 | Tests target ordinary settings | 11.1 |
| M10 | Missing schema reported completed | 11.3 |
| M11 | No application request rate limit | 12.3–12.4 |
| L01 | Schema prefix wildcard inconsistency | 13.5 |
| L02 | Weak result types and schemas | 13.3–13.4 |
| L03 | Partition support inconsistency | 13.6 |
| L04 | Missing public setup/security docs | 14.12, 15.7 |
| L05 | Unknown-tool error envelope | 13.7 |
| I01 | Broad future demo grants | 11.4, 14.12 |
| I02 | Duplicated limits and metadata | 13.8 |

Duplicate label loss is Medium in the detailed audit and High in the shorter review; treat as release-blocking correctness regardless. All paths below are starting points; verify current line numbers.

## 3. Phase 11 — Security and correctness

### 11.1 — Isolated integration testing (M09)

Inspect `tests/conftest.py`, `tests/test_connection_resilience.py`, `tests/test_database_permissions.py`, CI and Compose. Introduce explicit test-only connection configuration, disposable PostgreSQL instance and unique fixture marker created by the test provisioner. Require marker and expected database identity before any write-capable test; never fall back to application `.env`. Fail closed on missing or wrong marker, production configuration or ambiguous target. Use distinct Compose project/container/volume and ephemeral credentials; avoid collision with existing port 5433. Cleanup only resources created by the test run. Separate pure unit tests from database tests. Document a single safe local entry point and use it in CI. Test missing marker, wrong database, missing test settings and valid disposable target. Verify a non-test database is never modified. Commit: `test: isolate database integration fixtures`.

### 11.2 — Duplicate result labels (M05)

Inspect `database/query.py` and `database/connection.py` under `src/database_mcp/`. Psycopg dictionary rows overwrite duplicate labels. Preserve current unique-label dictionary contract. Recommended compatible fix: inspect cursor description after execution but before converting/fetching rows; reject duplicate labels with a sanitized actionable alias error. Do not rely on AST aliases alone (joins, wildcard projections and expressions). Ensure cursor and transaction close on rejection. Test `SELECT 1 AS duplicated, 2 AS duplicated`, ordinary joins, wildcard expansion, unique aliases, empty result with duplicate metadata, and subsequent successful request through MCP. No silent loss or auto-renaming. Positional output is an alternative only after explicit contract approval. Commit: `fix: reject ambiguous SQL result labels`.

### 11.3 — Audit scope integrity (M10)

Inspect `database/audit.py`, `quality_report.py`, schema discovery. Validate accessible scope before aggregation. Distinguish accessible empty schema from unavailable/nonexistent scope without revealing protected names. Propagate empty, partial and failed subreports; never mark unevaluated scope completed. Test missing, inaccessible, empty, valid and partially failed scope at database and protocol levels. Update the result contract and tests that currently encode misleading behavior.

### 11.4 — Effective role verification (H03, I01)

Inspect config, server lifespan, connection factory and SQL initialization. Define explicit approved production schemas/relations and role policy; obtain maintainer approval for policy defaults before enabling production enforcement. On startup inspect actual `current_user`, `session_user`, role attributes, reachable memberships (including SET ROLE paths), ownership and effective grants, including PUBLIC grants, executable objects and RLS bypass. Reject superuser, role/database creation, replication, bypass RLS and prohibited effective ownership/write privileges or memberships. Do not equate NOINHERIT with no ability to switch roles. Fail closed on unknown/unverifiable policy or catalog check errors in production. Validate each new physical connection or otherwise ensure identity invariants; document privilege drift and restart/revalidation requirements. Do not automatically revoke or grant privileges on user databases. Keep demo grants separate from production provisioning. Test benign reader, innocuously named superuser, owner, inherited and switchable privileged roles, unexpected grants and two tenant identities with RLS. Use isolated fixtures only. Verify TLS requirements remain intact. Role checks cannot establish tenant policy correctness without deployment-specific configuration.

### 11.5 — SQL relation and expression policy (M01)

Inspect SQLGlot validator, search path and query/explain paths. Define allowed relation kinds and schemas; resolve unqualified references using PostgreSQL semantics under the effective role, handle CTE scope and aliases correctly, reject ambiguous/unapproved objects and explicit/implicit disallowed catalogs. Consider views, functions, casts, operators, extensions and security-definer behavior; do not claim AST parsing alone is a sandbox. Restrict reachable executable objects via documented database ACL policy. Avoid check/use races where feasible; document residual DDL/privilege drift. Keep read-only transactions and least privilege as primary controls. Test quoted names, nested CTEs, joins, implicit catalog resolution, schema shadowing, approved views and denied objects. Never execute untrusted probes on a real database.

### 11.6 — Metadata visibility (M02)

Inspect `database/schema.py` and all metadata surfaces. Require table-level visibility for full constraint definitions or implement verified source/referenced-column visibility filtering. Apply consistent rules to descriptions, relationships, resources, diagrams and audits. Avoid revealing hidden names or business constants in errors. Test partially granted table with hidden-column constraint, foreign key to inaccessible object, full reader and RLS scenarios. Preserve authorized metadata.

### 11.7 — Uniform error boundaries (M03)

Inspect `security/errors.py`, `server.py:test_connection`, `tools/schema.py:get_relationships`, dynamic resources and startup. Reuse sanitizer with SDK-compatible signatures and correct tool/resource error envelopes. Handle expected validation errors separately from internal errors; keep safe actionable messages and correlation identifiers where useful. Do not log raw exception text, SQL literals, DSNs, credentials or sensitive identifiers. Preserve cancellation semantics. Test synthetic secret markers in tool, resource, startup and logging paths, including SDK wrapping; ensure no marker reaches client or captured logs. Do not swallow exceptions as successful results.

### 11.8 — Response budgets (H02)

Inspect query, profiling, preview, quality samples, resources, audit and serialization. Define configurable positive per-field, total UTF-8 serialized response and bounded fetch budgets; proposed starting limits 64 KiB per field and 1 MiB per response, subject to measured compatibility and maintainer review. Account for JSON escaping, binary encoding, nested objects, metadata and protocol overhead; distinguish application payload from wire envelope. Avoid fetching/materializing oversized values where feasible; for arbitrary SQL where pre-materialization cannot be guaranteed, restrict unsupported shapes or document residual risk and use process/workload isolation. Do not claim post-fetch slicing prevents memory exhaustion. Return explicit truncation flags/reasons or safe budget errors; never silently alter numeric results or produce invalid JSON. Test wide text, Unicode, bytea, JSON, aggregate values, many columns, exact boundaries and concurrent requests. Measure peak memory and responsiveness with bounded synthetic inputs. Keep row and statement limits.

### 11.9 — Runtime image remediation (H01)

Inspect Dockerfile, base image, runtime package inventory and Trivy report. Refresh to a verified patched compatible base, pin digest, remove unnecessary build/packaging tools from runtime without breaking imports, retain nonroot/read-only/capability restrictions. Rebuild and scan exact digest with fresh advisory database; record package, CVE, severity, fixed version, exposure and disposition. Do not assume all 61 High matches are exploitable; do not suppress findings to obtain a clean score. Require no unresolved fixable High/Critical findings for release unless explicitly approved with documented risk; unfixable findings need reachability assessment and mitigation. Run installed wheel and hardened container stdio smoke. Do not publish image yet.

## 4. Phase 12 — Performance and reliability

| Feature | Implementation requirements | Acceptance tests |
|---|---|---|
| 12.1 Shared pool (M04) | Use lifespan pool for all dynamic resources, following table resource pattern; no per-read settings/pool creation; close once at shutdown. | Repeated/concurrent resource reads use same pool; connection peak bounded; startup/shutdown and failure recovery. |
| 12.2 Nonblocking dispatch (M04) | Move synchronous DB work off SDK event loop via bounded worker execution or supported async pool; prefer minimal migration. Ensure context propagation and cancellation/transaction cleanup. | Short request remains responsive during slow synthetic query; cancellation does not leak connection; no unbounded worker queue. |
| 12.3 In-flight budget (M11) | Bound active and queued requests across tools/resources; align with pool and worker limits; reject overload safely. | Saturation, fairness, cleanup on exception/cancellation, recovery after overload. |
| 12.4 Rate limiting (M11) | Per-session/process rate policy for stdio, monotonic clock, bounded state, retryable errors; document scope and defaults. | Burst, sustained rate, refill, independent sessions where supported, no bypass through expensive resource paths. |
| 12.5 End-to-end deadline (M06) | Propagate monotonic request deadline across acquisition, statements, aggregation and serialization; clamp statement timeout to remaining budget; cleanup on timeout. | Multi-statement work cannot reset overall deadline; timeout during acquisition and query; subsequent request succeeds. |
| 12.6 Query pagination (M06) | Push detail limits into SQL for locks, connections, schema overview and audit; stable ordering, separate totals, explicit truncation. | Large fixture, exact totals, zero/edge limits, permission visibility, bounded fetch. |
| 12.7 Index analysis (M06) | Group candidates by relation before redundancy comparison; preserve composite/partial/expression/index validity semantics. | Existing correctness tests plus many-table fixture; compare output and runtime against baseline. |
| 12.8 Quality scans (M06) | Summary-only paths for scoring; avoid samples discarded by callers; reuse observations only when semantics agree. | Exact duplicate/null/orphan counts, composite keys, snapshot consistency, fewer queries. |
| 12.9 Benchmark | Build reproducible synthetic workload; capture latency p50/p95/p99, RSS, throughput, peak DB connections, errors and cancellation. | Report environment, dataset size, concurrency and limits; compare before/after; no fabricated throughput targets. |

Use proposed benchmark profiles of 1, 5 and 10 concurrent requests and small/medium/large synthetic fixtures, adjusted to available hardware. Record actual data widths and row counts. Set numerical latency/memory acceptance thresholds after baseline and maintainer review; hard resource bounds and no silent corruption are mandatory regardless.

## 5. Phase 13 — Quality and compatibility

| Feature | Implementation requirements | Acceptance tests |
|---|---|---|
| 13.1 Dependency floors (M07) | Reproduce SQLGlot 26.0.0 missing `exp.Revoke` and MCP 1.12.0 import incompatibility in temporary environments. Select tested compatible bounds, not guessed versions. | Minimum supported and normal resolver installs of actual wheel on 3.12/3.13; import and stdio smoke. |
| 13.2 Lock (M07) | Regenerate uv.lock with correct project metadata; use frozen/locked application and container builds; keep consumer package ranges compatible. | Lock freshness check, clean install, pip check, consistent CI/image inventory. |
| 13.3 Typing (L02) | Triage 145 reported diagnostics; type pool row factories, optional values and container shapes; avoid blanket ignores or Any casts. | Document initial/current mypy baseline; zero actionable diagnostics or explicit reviewed exceptions. |
| 13.4 Output contracts (L02) | Introduce typed models for high-use tools first; maintain JSON text fallback and existing clients; schema changes reviewed. | Validate actual payloads against advertised schemas, unique-label compatibility and error shapes. |
| 13.5 Schema discovery (L01) | Replace wildcard underscore misuse with literal prefix policy shared across discovery paths. | `pgsales` visible if authorized; actual system schemas excluded; tool/resource parity. |
| 13.6 Partitioned tables (L03) | Support parent relations with documented size/row semantics or explicitly mark unsupported consistently; do not double-count children. | Parent/leaf fixtures, discovery links, statistics and resource behavior. |
| 13.7 Protocol errors (L05) | Verify negotiated MCP spec and SDK dispatch; align unknown-tool JSON-RPC envelope if supported; prefer upstream-compatible fix over monkey patch. | Wire-level unknown tool versus known tool execution error; document upstream blocker if unresolved. |
| 13.8 Consolidation (I02) | Reuse limit resolver and authorized-column lookup where semantics match; avoid generic abstraction for its own sake. | Existing boundary and privilege tests remain valid; no behavioral drift. |
| 13.9 Regression quality | Strengthen all-tool/resource/prompt smoke tests with meaningful values, visibility and schema assertions; cover partial/failed audit branches. | Both interpreter suites pass, combined coverage >=98%, targeted regressions prove defects fixed. |

## 6. Phase 14 — GitHub and DevSecOps

Repository settings require maintainer authorization. Codex may inspect authenticated settings only with existing authorized access; do not request tokens in chat. If unavailable, provide exact manual steps and mark pending. Do not infer private alerts from unauthenticated 401 responses.

| Feature | Required work and evidence |
|---|---|
| 14.1 Dependabot | Enable dependency graph, alerts and security updates with approval. Add reviewed `.github/dependabot.yml` for supported Python, Docker and Actions ecosystems; verify actual manifest support, alert status and update PRs. |
| 14.2 CodeQL | Configure supported Python scanning (default setup or workflow, not redundant setups); review alerts and demonstrate successful scan. |
| 14.3 Secrets | Verify secret scanning and push protection; use redacted local history scan. If actual secret found, revoke/rotate first; history rewrite only with separate approval. |
| 14.4 Image scanning | Add Trivy or equivalent scan of built runtime image, archive redacted results, enforce reviewed severity policy from 11.9. |
| 14.5 Dependency scanning | Scan resolved lock and actual runtime inventory using pip-audit/OSV or equivalent; document differences and unavailable advisories. |
| 14.6 Static security | Run Bandit or equivalent; triage false positives individually with rationale; no blanket suppressions. |
| 14.7 Action pinning | Pin third-party actions to verified full commit SHAs with version comments; least-privilege permissions, safe PR triggers, no untrusted input interpolation or secret exposure. |
| 14.8 Reproducibility | Pin base and test images by verified digest, lock dependencies, document update cadence; distinguish reproducible inputs from bit-identical build claims. |
| 14.9 CI smoke | Build wheel/sdist, twine check, isolated wheel install and stdio smoke; build hardened container and smoke; retain matrix tests, Ruff, coverage and cleanup. |
| 14.10 Protection | Propose main rules requiring passing checks, PR review where feasible for solo maintainer, no force pushes/deletions and release-tag protection. Apply only after approval and verify no maintainer lockout. |
| 14.11 Scorecard | Configure OpenSSF Scorecard where supported, minimal permissions; review individual checks rather than chasing score. |
| 14.12 Public policy | Publish intended SECURITY.md with verified private reporting route, supported versions and response expectations; populate `.env.example` with placeholders only; correct ignore rules and docs URL; distinguish demo grants from production. Do not link unpublished Markdown guides. |

Do not claim a scan is clean if it did not run. Keep scanner versions, timestamps, database freshness and exit status. Review CI changes on development branch before requiring checks. Never use broad write permissions merely to make scanning work.

## 7. Phase 15 — Final validation and release

### 15.1 TLS and deployment
Provision isolated PostgreSQL with test CA and server certificate; verify `verify-full` with correct hostname and reject wrong hostname, untrusted CA and missing certificate. Document CA mount and remote hostname configuration for container deployments. Test rotation/reconnection where feasible; do not use production credentials.

### 15.2 Tenant and permission isolation
Use two synthetic tenant identities, RLS policies and restricted columns. Verify tools, resources, queries, metadata, audit and error paths respect policy. Include owner/BYPASSRLS negative startup cases. Record effective grants and residual assumptions; no universal tenant isolation claim.

### 15.3–15.4 Workload and recovery
Repeat benchmark on production-like catalog/row widths, concurrent benign requests, connection loss, pool exhaustion, deadline/cancellation and recovery. Record resource peaks and errors. Verify service responsiveness and bounded queues. Test failover only in isolated supported setup; document untested deployment topologies.

### 15.5–15.6 Independent-style re-audit
Repeat original audit against final candidate commit. Reproduce every original finding or verify regression evidence. Run both Python versions, full coverage, Ruff, mypy, dependency/secret/static/image scans, installed wheel and hardened image smoke, MCP Inspector and actual desktop client sessions where available. Mark unavailable checks unverified. Record new findings and reopen affected features. No production-ready claim solely from tests or scores.

### 15.7 Documentation
Update README with actual supported capabilities, setup, security boundaries, production role policy, budgets, error/truncation semantics, limitations and compatibility changes. Publish only maintained guides; do not link unpublished docs. Update changelog and migration notes, including any new production settings. Ensure package metadata, lock and installed server version agree.

### 15.8 Release gate
Proposed v1.1.0 only if changes are backward compatible or clearly documented; breaking wire/config changes may require a major version or explicit migration decision. Do not change existing tag/release. Obtain explicit maintainer approval before publishing/tagging. Build clean artifacts, verify hashes, inspect archives for secrets, run twine strict check, test actual wheel and image, verify hosted CI and protected release branch. Publish release notes with fixes, migration and residual risks. PyPI/image registry publication requires separate approval.

## 8. Final acceptance checklist

- [ ] All 21 findings have verified closure or explicitly approved residual disposition; no unresolved release-blocking correctness/security issues.
- [ ] Integration tests refuse unsafe targets; all tests pass on Python 3.12 and 3.13; combined coverage >=98%.
- [ ] Duplicate labels cannot silently lose data; unavailable audit scope cannot appear successful.
- [ ] Production role verification fails closed; authorized scope and RLS tests pass; TLS negative tests pass.
- [ ] All public error surfaces sanitized; response budgets, concurrency and deadlines verified with measured memory and latency.
- [ ] Exact runtime image scanned; fixable High/Critical advisories remediated or explicitly risk-accepted; remaining advisories assessed.
- [ ] Compatible dependency floors and fresh lock verified; CI and release artifacts pass smoke tests.
- [ ] GitHub security settings verified or explicitly pending; required checks and release protection approved.
- [ ] Actual MCP inventory and protocol contracts verified; desktop integration evidence accurately described.
- [ ] Final report, migration notes and release approval complete.

## 9. Progress report template (after every feature)

```text
Feature / finding IDs:
Status: complete | partial | blocked
Root cause and fix:
Files changed:
Regression evidence:
Commands and actual results:
Full suite / coverage / lint:
Security and compatibility implications:
Commit SHA / branch / push / CI:
Remaining risks or approval needed:
Next feature:
```

Final report must include a 21-row finding closure matrix, actual test/scanner/benchmark results, before/after comparisons, exact candidate commit and image digest, manual GitHub settings evidence, unresolved risks and go/no-go recommendation. Scores may be reassessed with justification but are not release gates or certifications. Never invent results, commit counts, successful pushes or production readiness.
