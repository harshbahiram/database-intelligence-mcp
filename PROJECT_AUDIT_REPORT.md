# Database Intelligence MCP v1.0.0 audit

**Decision — suitable for a controlled pilot with a dedicated, verified PostgreSQL reader. Defer a general production rollout.** The highest priorities are the runtime image's High-severity advisory matches, the absence of a response-size budget, and the possibility of deploying a privileged role under an innocuous name. The first is a scanner observation. The latter two are confirmed gaps whose consequences depend on deployment and workload.

Audited on 10 December 2026 at tag `v1.0.0`, commit `92cbd2152854e5db2569f7548d6d6f5b5545e410`, on `dev-harsh`. The locally fetched `origin/main` had the same file tree. Paths and line numbers below refer to the tag. This report is the sole project edit.

## Executive summary

- Both Python versions passed all **1,343 tests** on a newly initialized PostgreSQL 16.16 instance. The suite exercises real database permissions, transaction recovery and the MCP SDK. It reached **99.19% statement-plus-branch coverage** on each version.
- All **28 tools, 5 fixed resources, 2 resource templates and 10 prompts** were present. The installed wheel and hardened container worked over real stdio. MCP Inspector independently listed 28 tools. Claude Desktop and VS Code/Copilot have configuration-level evidence only.
- PostgreSQL denied the prohibited writes and restricted-column reads covered by the tests. Identifiers in generated data-quality SQL are quoted and values are bound. No unauthorized persistent write, access to a denied row value, or production credential exposure was established. The validator checks SQL syntax and names. It does not verify the identity or privileges of every object PostgreSQL resolves.
- The release archives match their published hashes and the tagged Python source. Two installer-accepted dependency combinations failed to import the server. The lockfile names version `0.1.0`, CI and Docker resolve packages independently, and the public GitHub API reported both development and default branches unprotected.
- Normal, small inputs revealed silent data loss for duplicate SQL output labels and a successful aggregate audit status for a nonexistent schema. Two tool error paths returned an internal synthetic exception message to the client.

### Scores

These are engineering judgments on the tagged release, each out of 100. They weigh observed behavior, operational impact, prerequisites and test evidence. A scanner severity or coverage percentage does not directly determine a score.

| Area | Score | Basis |
| --- | ---: | --- |
| Security | 70 | Real reader ACLs, read-only transactions, TLS validation in production mode and defensive SQL composition. Effective-role verification, catalog policy, diagnostic redaction and payload budgets need work. |
| Code quality | 77 | Readable modules and consistent context managers. Duplicate projection labels lose values, result shapes are weakly typed, and mypy reported 145 diagnostics. |
| Architecture | 74 | MCP registration, database access and pure analyzers are largely separate. Resource handlers construct separate pools, and synchronous database calls occupy the SDK event loop. |
| Performance | 62 | Server-side cursor, statement and lock timeouts, opt-in quality scans and table caps. Several limits apply after materialization, scans repeat, and index comparisons cross table boundaries. No production-scale capacity benchmark was available. |
| Testing and reliability | 86 | Both interpreters, real PostgreSQL ACL checks, recovery and protocol tests passed. Fixture isolation, dependency floors, result integrity, workload limits and error-path coverage have identifiable gaps. |
| Deployment and supply chain | 66 | Releasable archives, read-only CI token and hardened container execution. Known image advisories, mutable build inputs, a stale lock and unprotected branches reduce assurance. |

## Scope and verification

The tag contains 139 tracked files, including 58 application Python files, 52 Python files under `tests/`, 10 SQL initialization/fixture scripts, two smoke scripts, two client examples, four screenshot assets, one GitHub workflow, the lockfile, Docker and Compose configurations, project metadata, license and README. Review included static analysis across all application modules, AST inspection of application and test files, all collected tests, the SQL scripts in execution order, live SDK registration and release archive contents. The local security policy, ignored editor configuration and ignore rules were also inspected. The integration guides named in the IDE tabs were absent from the checkout and tag. The tracked `docs/` tree contains screenshots only.

The integration target was a dedicated, loopback-published PostgreSQL 16 container with temporary storage and newly generated credentials. Tests received explicit connection settings. No test targeted the user's configured database. Release installs and scanner outputs used temporary environments. Public GitHub queries were read-only and unauthenticated. The audit database, audit-only image tag and temporary working directory were removed after verification.

| Check | Result |
| --- | --- |
| Python 3.12.15 / PostgreSQL 16.16 | 1,343 passed in 36.48 s. Fresh interpreter and frozen dependency environment, tagged source on the import path. |
| Python 3.13.7 / PostgreSQL 16.16 | 1,343 passed in 21.35 s using the existing project environment. |
| Coverage | Both runs measured 1,626 statements, 8 missed, 484 branches, 9 partial branches, 99.19% combined. CI threshold is 98%. The audit used fresh coverage data. |
| Ruff 0.17.6 | `ruff check --no-cache .` passed. `ruff format --check --no-cache .` reported all 113 files formatted. |
| Static typing | mypy targeting 3.13, installed dependencies and silent import following reported 145 errors in 22 of 58 files. Examples include row-factory typing, optional values and container annotations. This is an additional audit check outside the CI gates. |
| Dependencies | `pip check` passed for the existing environment and the Docker build. `uv lock --check --offline` failed. Frozen OSV audits for 3.12/Windows and 3.13/Linux each reported zero known vulnerabilities across 51 packages. See M07 for installation differences. |
| Bandit | Application source, 5,259 scanned lines, zero findings, zero skipped tests or suppressed lines reported by Bandit. It cannot determine PostgreSQL name resolution or validate connection privileges. |
| Git and secrets | Gitleaks 8.30.0, redacted, all-ref log scan, 61 commits processed by the scanner, zero alerts. Git enumerated 91 reachable commits. A separate comparison against 345 reachable named blobs found neither configured database password. No historical tracked local `.env` was found. Screenshot OCR found no credential assignment syntax. Pattern scans and OCR have false negatives. |
| Image | Docker build passed. Trivy 0.69.3 scanned the exported runtime image. 246 Debian and 8 Python package/advisory matches. Severity detail and fix availability appear in H01. OSV and Trivy cover different inventories. |
| Distribution | Wheel and sdist passed `twine check --strict`. Both contained all 58 tagged application files with matching contents after newline normalization and matching README text. Both contained the license. Archive inspection found no `.env`, `.git` or `.vscode` path. All three local release files matched GitHub's SHA-256 asset digests. |
| Fresh install and runtime | Installed the actual release wheel in a new environment and passed the repository's stdio package smoke. The built image negotiated MCP `2025-11-25`, reported read-only mode, returned the expected result for a scalar query, and listed 28/5/2/10. Tested with a read-only root, all capabilities dropped, no-new-privileges, tmpfs and the isolated database network. |
| GitHub CI and release | Both hosted Python matrix jobs were successful for the audited commit. GitHub has a v1.0.0 release with wheel, sdist and checksum manifest. PyPI's version-specific endpoint returned 404. The README's source-install route is valid. [CI run](https://github.com/harshbahiram/database-intelligence-mcp/actions/runs/48588085758) · [Release](https://github.com/harshbahiram/database-intelligence-mcp/releases/tag/v1.0.0) |

## Findings

**Evidence labels.** Observed means a command, SDK response, generated artifact or public API demonstrated the behavior. Source-confirmed means the cited implementation establishes the condition. Conditional impact identifies the additional privilege, data or workload needed for harm. The register contains 3 High, 11 Medium, 5 Low and 2 Informational findings. No Critical application vulnerability was confirmed.

### High

**H01 — Runtime image includes packages with High-severity advisories. Observed artifact, conditional exploitability.** `Dockerfile:1`, `Dockerfile:13`, `Dockerfile:17`, `Dockerfile:30`. The runtime inherits Debian packages and Python packaging tools. The tested build resolved its base to digest `sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7`. Trivy reported the following package/advisory pairs. A single advisory can affect several binary packages.

| Inventory | Critical | High | Medium | Low | Unknown | High matches with a listed fix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Debian | 0 | 56 | 83 | 89 | 18 | 9 |
| Python in image | 0 | 5 | 2 | 1 | 0 | 5 |

Debian's 246 matches represented 113 distinct IDs. Examples with available fixes were glibc `2.41-12+deb13u5` → `2.41-12+deb13u6` (CVE-2026-136270), OpenSSL `3.5.9-1~deb13u1` → `3.5.10-1~deb13u1` (CVE-2026-107494 and CVE-2026-124709), and libzstd `1.5.7+dfsg-1` → `1.5.7+dfsg-1+deb13u1` (CVE-2026-124851). The Python High matches involved msgpack 1.1.2, setuptools 70.3.0 and urllib3 2.7.0. The image's pip vendor manifests independently listed the first two versions. These packages have a different exposure profile from the server's direct runtime imports. Deployment carries known affected component versions. Reachability from MCP requests was not established. 

**Remediation**

rebuild on a verified patched base, remove unnecessary packaging tools from the runtime, scan the resulting image digest, and record a reachability assessment for outstanding High matches without vendor fixes. OWASP A03:2025.

**H02 — A small row limit can still produce a very large response. Source-confirmed, conditional availability risk.** `src/database_mcp/database/query.py:81`, `src/database_mcp/database/query.py:149`, `src/database_mcp/database/profiling.py:203`, `README.md:290`. The named cursor bounds row count, but a row can contain arbitrarily wide text, binary or aggregate values within PostgreSQL limits. The application materializes values before MCP serialization. A database statement timeout does not bound Python serialization or client memory. A legitimate large field can consume substantial memory or make the stdio service unresponsive. 

**Remediation**

specify per-field and total serialized-byte budgets, represent truncation explicitly and bound what crosses from PostgreSQL where possible. Verify with synthetic wide rows, memory measurements and a responsive second request. No exhaustion test was performed. CWE-770, OWASP A06:2025.

**H03 — Production startup accepts a privileged role with a different name. Source-confirmed deployment risk.** `src/database_mcp/config.py:65`, `src/database_mcp/config.py:69`, `src/database_mcp/server.py:42`, `scripts/database/10-permission-hardening.sql:3`. Production settings require verified TLS and reject the literal role name `postgres`. Startup waits for connectivity but does not check effective role attributes, membership, object ownership or RLS bypass. The sample role does have restrictive attributes, and the tests verified that role. An operator pointing the server at an existing database can still configure a superuser, owner or broadly privileged reader. Read-only transactions do not limit which authorized rows that identity can read. 

**Remediation**

in production, inspect effective privileges at startup, fail closed on prohibited role attributes/memberships, and check intended schema ownership, grants and RLS policy against a documented deployment role. Add positive and negative role fixtures. No privileged deployment or cross-tenant read was observed. CWE-272, OWASP A01/A02:2025.

### Medium

**M01 — SQL schema policy depends on spelling and leaves object resolution to PostgreSQL. Source-confirmed policy gap.** `src/database_mcp/security/sql_validator.py:73`, `src/database_mcp/security/sql_validator.py:87`, `src/database_mcp/database/connection.py:15`, `tests/test_adversarial_sql.py:101`. Table validation examines the explicit schema token. The session search path includes the system catalog, and function validation compares parsed names without checking resolved database object identities. Views, casts, operators, extensions and trusted database functions also have semantics outside this AST check. Catalog metadata available to the reader can exceed the apparent scope of a schema-name filter. This review established neither privilege escalation nor arbitrary writes. 

**Remediation**

define the supported relation and expression policy, resolve allowed relations under the effective role, preserve CTE handling, restrict executable objects in reachable schemas and document metadata visibility. Add policy tests for implicit and explicit object resolution. PostgreSQL ACLs remain essential. CWE-863, OWASP A01:2025. [PostgreSQL schema search path](https://www.postgresql.org/docs/16/ddl-schemas.html)

**M02 — Table descriptions can return constraint metadata beyond selected columns. Source-confirmed, disclosure depends on schema.** `src/database_mcp/database/schema.py:48`, `src/database_mcp/database/schema.py:64`, `src/database_mcp/database/schema.py:77`, `scripts/database/04-security-test.sql:35`. One visible column is enough to proceed to a table-wide catalog query for constraint names and definitions. A constraint can name other columns, referenced objects or business-rule constants. This is metadata exposure at the application boundary. The denied column values remain protected by PostgreSQL. 

**Remediation**

apply an explicit metadata policy to constraint definitions, include source and referenced-column visibility, or require table-level access for full definitions. Test a synthetic partially granted table with a constraint on a hidden column. CWE-200.

**M03 — Two tools return raw exception details and dynamic resources lack a uniform error boundary. Observed on tools, source-confirmed on resources.** `src/database_mcp/server.py:87`, `src/database_mcp/tools/schema.py:37`, `src/database_mcp/resources/database.py:22`, `src/database_mcp/resources/schema.py:51`, `src/database_mcp/resources/table.py:20`, `src/database_mcp/security/errors.py:44`. In-memory MCP requests to `test_connection` and `get_relationships` both returned a harmless marker injected into a database exception. Most tools use a sanitizer. The two handlers go straight from SDK to database. In the installed SDK, tool and resource wrappers include exception text. Genuine errors may reveal identifiers or connection details. 

**Remediation**

apply consistent sanitization to tool, resource and startup boundaries, and keep structured log fields safe. Assert through the protocol that synthetic internal text is absent. No real secret was returned in this check. CWE-209, OWASP A10:2025.

**M04 — Synchronous database work blocks the MCP event loop, and three resource paths open new pools. Source-confirmed.** `src/database_mcp/server.py:39`, `src/database_mcp/tools/query.py:45`, `src/database_mcp/resources/database.py:25`, `src/database_mcp/resources/schema.py:26`, `src/database_mcp/resources/schema.py:56`. MCP 1.30.0 invokes synchronous tool functions inline in `mcp/server/fastmcp/utilities/func_metadata.py:115`. Resource reads also reload settings, open a pool, wait and close it. A long scan can delay unrelated requests and cancellation on that server process. Per-read pools add connection setup and can exceed the intended shared pool budget. Context managers do close the pools. 

**Remediation**

reuse lifespan context as in `src/database_mcp/resources/table.py:25`. Move blocking operations off the event loop using bounded concurrency or adopt the async pool. Measure cancellation, tail latency and peak connections under concurrent benign requests.

**M05 — Duplicate SQL output labels silently discard data. Observed correctness defect.** `src/database_mcp/database/connection.py:42`, `src/database_mcp/database/query.py:149`, `src/database_mcp/database/query.py:151`. A two-column projection with the same label and values 1 and 2 returned a single dictionary entry containing 2. Column metadata still carries two positions. Ordinary joins can produce this shape. An assistant can then report a value against the wrong column. 

**Remediation**

preserve positional data and column metadata, or detect duplicate labels and require explicit aliases. Preserve the existing unique-label contract and test both paths through MCP.

**M06 — Some limits bound the displayed list after all work has been done. Source-confirmed scalability risk.** `src/database_mcp/database/locks.py:125`, `src/database_mcp/database/connections.py:127`, `src/database_mcp/database/schema_overview.py:105`, `src/database_mcp/database/audit.py:71`, `src/database_mcp/analyzers/index_recommendations.py:95`. Lock and session rows, schema objects and recommendations are fetched or computed before slicing. Redundancy analysis compares every candidate with candidates across the entire schema before filtering by table. Duplicate and orphan summaries run separate full summary/sample queries at `src/database_mcp/database/data_quality.py:110` and `:404`. Quality scoring requests samples it then discards at `src/database_mcp/database/quality_score.py:49` and `:84`. Per-statement timeouts restart with each statement in an audit. 

**Remediation**

separate total aggregates from paged details, group candidate indexes by relation, provide summary-only quality paths, and implement an end-to-end deadline. Keep accurate totals and truncation flags. Peak memory and latency on a production-sized catalog remain unmeasured.

**M07 — The dependency lock is stale and supported version ranges admit broken installations. Observed.** `pyproject.toml:7`, `pyproject.toml:41`, `pyproject.toml:44`, `uv.lock:352`, `src/database_mcp/security/sql_validator.py:24`, `.github/workflows/ci.yml:70`, `Dockerfile:13`. The lock records project version 0.1.0. Independent tests of the release wheel found that SQLGlot 26.0.0 with MCP 1.30.0 fails at import because `exp.Revoke` is missing. MCP 1.12.0 with the resolver-selected Pydantic 2.14.4 fails to import the SDK's `eval_type_backport` dependency, including with SQLGlot 29.0.1. The normal fresh install did work with MCP 1.30.0 and SQLGlot 29.0.1. The clean wheel/image installations also selected Psycopg 3.3.10 whereas the lock used 3.3.9. 

**Remediation**

establish tested compatible bounds, regenerate the lock, check freshness in CI, use a locked application/container build, and exercise minimum and normal consumer installations. Keep testing the actual installed wheel.

**M08 — The repository branches have no visible protection, and CI inputs are mutable. Observed settings and source.** `.github/workflows/ci.yml:15`, `:59`, `:62`, `:69`, `:124`, `Dockerfile:1`, `docker-compose.yml:3`. The public API returned `protected: false` for both `main` and `dev-harsh`, an empty repository ruleset list and no applicable rules for main. CI uses major-version action tags, floating base tags and fresh pip resolution. Its token has read-only contents permission. A changed upstream input can change the build, and repository branch protection does not currently enforce the passing checks. No evidence of tampering was found. 

**Remediation**

require review and matrix checks on the release branch, protect release tags, pin actions by full commit SHA and deployed images by digest. Add a reviewed update process. Settings changes require maintainer approval. OWASP A03/A08:2025. [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)

**M09 — Integration tests default to the application's configured database. Source-confirmed operational risk.** `tests/conftest.py:11`, `tests/test_connection_resilience.py:12`, `tests/test_database_permissions.py:175`, `tests/test_database_permissions.py:189`, `README.md:320`. Fixtures load ordinary `Settings()`. Permission tests deliberately request a read-write transaction and attempt DDL, expecting PostgreSQL to deny it. On an accidentally privileged target, a DDL statement can succeed and commit when its transaction context exits, before the outer expected-exception assertion fails. 

**Remediation**

provision a disposable target for integration tests, pass test-only connection settings, and check an instance-specific fixture marker before write-capable tests. Make local and CI entry points use that isolation. The audit used a fresh container.

**M10 — Aggregate audit can report completion for a nonexistent schema. Observed reporting defect.** `src/database_mcp/database/audit.py:102`, `:166`, `:169`, `src/database_mcp/database/quality_report.py:121`, `tests/test_quality_report.py:118`. On a fresh fixture, the quality report for an absent schema returned `no_tables`. The combined schema and data-quality audit for the same input returned `completed`. The aggregate only recognizes failed and partial quality results. A typo or visibility mismatch can therefore look like a successful assessment. 

**Remediation**

validate accessible scope at entry and propagate an explicit unevaluated or empty-scope result through the summary. Distinguish an accessible empty schema from an unavailable scope without revealing protected names.

**M11 — Tool calls have no application-level rate limit. Source-confirmed protocol and availability gap.** `src/database_mcp/server.py:53`, `src/database_mcp/server.py:58`, `src/database_mcp/database/connection.py:37`. Registration invokes ordinary handlers. The pool limits concurrent database connections, but it does not limit the rate of tool invocations, including calls that never acquire a connection. The negotiated MCP tools specification requires rate limiting. In a local stdio deployment a trusted client limits exposure, though repeated expensive requests can still starve other requests. 

**Remediation**

add a per-session request rate and an in-flight budget, with explicit retryable errors. Exercise those controls with bounded benign requests. [MCP tools security considerations](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#security-considerations)

### Low

**L01 — Legitimate schema names can disappear from tool discovery. Observed predicate behavior.** `src/database_mcp/database/schema.py:9`, `src/database_mcp/database/schema_overview.py:30`. The underscore in the tool's SQL LIKE pattern is a one-character wildcard. PostgreSQL confirmed that the ordinary name `pgsales` was excluded by this predicate. The resource checks the literal three-character prefix and treats that name differently. 

**Remediation**

share the literal prefix check and exercise the same names through both discovery paths.

**L02 — Published result types and static annotations leave contract errors hard to detect. Observed.** `src/database_mcp/tools/query.py:45`, `src/database_mcp/database/schema.py:14`, `src/database_mcp/analyzers/quality_scoring.py:111`, `src/database_mcp/visualization/er_diagram.py:71`. All 148 application functions have a return annotation, but 64 use bare `dict`. Runtime discovery advertised output schemas for only 5 of 28 tools. Generic pool annotations also lead mypy to infer tuple rows where the code expects dictionaries. The wire smoke observed permissible JSON text results. Clients that assume every result has `structuredContent` can fail. 

**Remediation**

type the pool's row shape and result models for high-use tools, maintain text fallback, and validate representative payloads against their advertised schemas. Missing optional output schemas alone do not violate MCP.

**L03 — Partitioned tables are discoverable but lack the ordinary table resource path. Source-confirmed scope inconsistency.** `src/database_mcp/database/schema_overview.py:67`, `src/database_mcp/resources/schema.py:66`, `src/database_mcp/database/table_overview.py:38`, `src/database_mcp/database/schema.py:164`. Discovery identifies partitioned parents, yet links, resource validation and statistics accept ordinary tables only. Clients cannot follow the same workflow for a partitioned parent. 

**Remediation**

support partitioned parents with explicitly defined size/row semantics, or surface the support distinction at discovery. Add a parent/leaf fixture.

**L04 — Some public setup and security documentation is missing from the distribution workflow. Observed.** `.gitignore:50`, `.gitignore:73`, `pyproject.toml:59`, `README.md:68`, `README.md:295`. The checked-in environment example is a zero-byte blob; configuration is in the README. The documentation URL points to screenshots, the local security policy is ignored, and the named integration guides are absent from the tag. The README does contain usable source installation, client examples and a private-reporting instruction. 

**Remediation**

publish the intended security policy and supported guides, point package metadata at the maintained documentation and populate the example with placeholders. Include a concrete private reporting channel.

**L05 — Unknown tool names use the execution-error channel. Observed protocol mismatch.** `tests/test_mcp_integration.py:366`, `src/database_mcp/server.py:53`. The passing integration test expects `isError` for an unknown name. The negotiated specification describes unknown tools as JSON-RPC protocol errors. A client that distinguishes protocol failures from execution failures may choose the wrong recovery action. This behavior comes through the SDK dispatch path. 

**Remediation**

align the SDK/dispatch behavior with the negotiated protocol and assert the error envelope at the wire boundary. Continue to return ordinary execution errors for failures inside a known tool. [MCP tool error handling](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#error-handling)

### Informational

**I01 — Sample grants include future public tables created by the initializing role. Source-confirmed deployment consideration.** `scripts/database/01-init.sql:17`, `:19`, `docker-compose.yml:18`, `README.md:96`. The sample intentionally grants broad read access and initializes fixtures. If reused in a business database, new tables from that owner in the same schema can become readable without individual review. 

**Remediation**

provision production grants for approved schemas, views or columns, with default privileges scoped to the intended owners. Keep the demo initialization separate from production migrations.

**I02 — Limit checks and metadata selection are duplicated. Source-confirmed maintenance cost.** `src/database_mcp/database/query.py:11`, `:35`, `:132`, `src/database_mcp/database/data_quality.py:25`, `:166`. The common limit helper coexists with copies. Multiple queries implement similar authorized-column rules, and null analysis reads metadata before validating it again. This raises maintenance cost and the chance that future privilege checks diverge. 

**Remediation**

reuse the existing limit resolver and consolidate column lookup where the relation kinds, visibility and snapshot requirements agree. No confirmed dead production module was identified.

## MCP protocol and clients

The real client/server integration cases at `tests/test_mcp_integration.py:23` and the equality assertion at `tests/test_mcp_integration.py:150` cover the entire registered tool set. Independent JSON Schema validation accepted all 28 advertised input schemas and the supplied valid arguments. Actual responses for all five tools with an output schema validated against that schema. The other 23 tools have no advertised output schema. The package smoke handles both JSON text and structured results at `scripts/package_smoke_test.py:13`.

| Surface | Verified inventory |
| --- | --- |
| Server and schema (7) | `server_status`, `test_connection`, `list_schemas`, `list_tables`, `describe_table`, `get_relationships`, `get_table_statistics` |
| Queries and performance (8) | `preview_table`, `validate_query`, `execute_query`, `explain_query`, `analyze_indexes`, `get_index_usage_summary`, `detect_missing_foreign_key_indexes`, `recommend_indexes` |
| Data quality (6) | `detect_duplicates`, `detect_null_values`, `detect_orphan_records`, `profile_column`, `score_table_quality`, `generate_data_quality_report` |
| Operations, visualization and audit (7) | `get_database_health`, `get_database_size`, `get_active_connections`, `analyze_table_maintenance`, `get_database_locks`, `generate_er_diagram`, `generate_audit_report` |
| Fixed resources (5) | `database://server/info`, `database://server/capabilities`, `database://server/security`, `database://overview`, `database://schemas` |
| Resource templates (2) | `database://schemas/{schema}`, `database://schemas/{schema}/tables/{table}`. Both were read with fixture names and returned JSON. |
| Prompts (10) | `explore_database`, `analyze_table`, `audit_database`, `optimize_query`, `review_indexes`, `analyze_execution_plan`, `audit_data_quality`, `diagnose_database_health`, `diagnose_lock_contention`, `review_database_maintenance` |

| Client | Evidence and boundary |
| --- | --- |
| MCP Python SDK | In-memory execution of all tools, reads of all fixed resources and both template forms, and retrieval of all prompts. Separate stdio initialization with the installed wheel and Linux image. |
| MCP Inspector | Official Inspector 2.18.0 CLI on portable Node 24.22.1 launched the server over stdio and returned 28 tools. The graphical Inspector and README's interactive launcher were not exercised. [Inspector documentation](https://modelcontextprotocol.io/docs/tools/inspector) |
| Claude Desktop | `examples/claude_desktop_config.json:2` parses and uses the documented `mcpServers` launch structure. The module entry point and stdio transport worked independently. The README explains executable/password substitution and the plaintext local config. No logged-in Desktop session was exercised. [Local client configuration](https://modelcontextprotocol.io/quickstart/user) |
| VS Code and GitHub Copilot | `examples/vscode_mcp_config.json:2` parses and specifies `servers`, stdio, a Python command and environment substitution. This matches VS Code's server configuration. The editor trust flow, credentials inherited by the editor, tool approval and a real Copilot model turn were not exercised. GitHub-hosted Copilot agent configuration is a separate deployment and was not verified. [VS Code MCP documentation](https://code.visualstudio.com/docs/agent-customization/mcp-servers) |

## PostgreSQL, testing and deployment evidence

**Access controls and transactions.** The connection factory uses libpq conninfo construction, a dictionary row factory, configured pool/acquisition bounds, lock and statement timeouts, an idle-in-transaction timeout and a fixed search path. The query and explain paths validate one AST, generate PostgreSQL SQL and start explicit read-only transactions. EXPLAIN uses `ANALYZE FALSE` at `src/database_mcp/database/performance.py:36`. Tests exercised denied writes even after requesting a read-write transaction, denied role switching, restricted-column reads, pool exhaustion, replacement of closed connections and successful reuse after errors. Parameter binding and identifier composition were reviewed separately from execution of caller-supplied SQL. They protect different boundaries.

**Database correctness.** Fixtures cover ordered composite foreign-key mappings, permuted leading keys for B-tree coverage, invalid/partial/expression/covering index distinctions, duplicate excess counts, null denominators, composite orphan handling and table-level quality weights. `src/database_mcp/analyzers/quality_scoring.py:82` rescales weights over available dimensions and reports their coverage. `src/database_mcp/database/data_quality.py:66` uses one repeatable-read observation for duplicate summary and sample. An audit across tools uses separate observations, disclosed at `src/database_mcp/database/audit.py:240`. Index suggestions quote identifiers and remain advisory. Zero scans alone do not establish that an index can be dropped. These properties were verified on small fixtures. Index usefulness under a real workload and RLS-dependent interpretation of orphan counts require deployment-specific validation.

**What the tests demonstrate.** `tests/test_database_permissions.py:189` asserts actual PostgreSQL exceptions. `tests/test_mcp_integration.py:182` checks exact columns, values and counts. The recovery tests perform a subsequent successful operation. These are behavior assertions. By comparison, the all-tool loop at `tests/test_mcp_integration.py:138` mostly checks successful nonempty content, resource cases at `:397` accept any JSON dictionary, and the prompt loop at `:427` accepts nonempty text. Other tests supplement them. Prompt suites also check phrases repeatedly, e.g. `tests/test_performance_prompts.py:92` and `:119`. Such assertions protect wording but offer little evidence about database authorization. The test at `tests/test_quality_report.py:118` even codifies the empty result for an unknown schema. M05 passed unnoticed by the entire suite.

**Missing regression evidence.** Add targeted tests for duplicate labels, partial-grant constraint definitions, RLS tenant separation, effective production-role rejection, redaction across every MCP surface, limits on serialized values, queue saturation/cancellation, partition parents, and end-to-end handling of empty audit scope. Use synthetic fixtures and assert values, errors, visibility and bounds. Existing coverage misses include the aggregate audit's partial/failed quality branches at `src/database_mcp/database/audit.py:173` and `:176`. Preserve the existing database-backed permission and recovery tests.

**Dependency and packaging detail.** A separate pip-audit scan inventoried 71 entries in the existing environment and reported no known advisories. It skipped the local project, which was unavailable on PyPI and installed as editable metadata version 0.1.0. The application imported from the tagged checkout. Consequently `database://server/info` can report that stale installed version via `src/database_mcp/resources/server.py:20` in this workspace. The release archives identify themselves as 1.0.0. The clean wheel smoke is the stronger evidence for distribution behavior. Hash agreement corroborates artifact identity, while independent build provenance and signing remain unverified.

**GitHub controls and CI.** The sole tracked workflow has read-only contents permission, a bounded matrix job, isolated PostgreSQL initialization, lint/format gates and a 98% coverage gate. The workflow ends after reports and cleanup. It does not enforce the package smoke, container smoke, image scan or a dependency vulnerability scan. No Dependabot version-update YAML or explicit CodeQL workflow exists in the tag. GitHub returned 401 for Dependabot alerts/automated fixes, CodeQL default setup and alerts, and secret-scanning alerts. Secret scanning, push protection, organization policy and any private alerts remain **unknown**. Public branch status and the empty rules endpoints support M08 independently. No GitHub setting was changed. [Main branch status](https://api.github.com/repos/harshbahiram/database-intelligence-mcp/branches/main) ? [Development branch status](https://api.github.com/repos/harshbahiram/database-intelligence-mcp/branches/dev-harsh) ? [Repository rulesets](https://api.github.com/repos/harshbahiram/database-intelligence-mcp/rulesets)

**Container and deployment boundaries.** `Dockerfile:24` and `:34` create and select a non-root user. `compose.mcp.yml:31`–`:40` adds filesystem and privilege restrictions. The sample database port binds to loopback at `docker-compose.yml:14`. The merged Compose configuration passed validation. Production TLS validation requires `verify-full` and a root CA setting. For the Compose sample, `compose.mcp.yml:10` fixes the sample DB hostname and `:24` supplies a certificate path string without mounting a CA. A remote production deployment needs corresponding host and certificate provisioning. The disposable database used local non-TLS traffic. Certificate rotation, a real production TLS handshake, failover during an active call, sustained load and provider-side retention were not tested.

The security review used OWASP Top 10:2025 as a classification aid. Access control, deployment configuration, supply-chain integrity and exceptional conditions were the principal areas of concern. The query review also considered CWE-89 injection. No confirmed injection exploit was identified. CWE references above describe weakness classes and do not constitute a compliance certification. [OWASP Top 10:2025](https://top10.owasp.org/2025/) · [PostgreSQL 16 schema privileges](https://www.postgresql.org/docs/16/ddl-schemas.html)

## Prioritized remediation and acceptance

| Priority | Work | Acceptance evidence |
| --- | --- | --- |
| P0 — Before general rollout | Rebuild and triage the deployment image (H01). Verify the effective reader and exposed data scope for each production database (H03, M01, M02). Bound response bytes and redact every public error path (H02, M03). | Scan the exact deployment digest, document remaining reachable advisories, reject a synthetic privileged role, verify RLS/column visibility with two test identities, and demonstrate bounded results and sanitized errors over stdio. |
| P1 — Before the next release | Fix duplicate column handling and audit scope (M05, M10). Correct dependency floors and lock metadata (M07). Isolate integration fixtures (M09). Have the maintainer review branch and release protections (M08). | Both Python matrix jobs pass from fresh environments. Minimum and normal wheel installs negotiate MCP. The test suite refuses an unmarked database. Contract tests preserve both values or return an actionable alias error. Missing scope cannot produce a successful assessment. |
| P1 — Before wider or concurrent use | Reuse the shared pool, avoid blocking dispatch, add rate and deadline controls and push detail limits down (M04, M06, M11). | Measure request latency, resident memory and connections using representative catalog and row widths. A short request remains responsive while a longer call runs or is cancelled. Totals and truncation flags remain correct. |
| P2 — Maintenance | Tighten result types and wire error tests, align discovery, document partition support, restore maintained docs and clarify grant scope (L01–L05, I01–I02). Add package, container and scanner checks to CI. | Validate schemas and real output at release time, track the type-check baseline, and demonstrate the supported editor launchers on synthetic data before claiming desktop end-to-end compatibility. |

**Release assessment.** The tagged code supports a monitored, trusted-client pilot with an independently verified least-privilege role, bounded workload and reviewed runtime image. Production sign-off for sensitive data or untrusted workloads should wait for the P0 controls and the relevant P1 correctness and isolation tests. No remediation was implemented as part of this audit.
