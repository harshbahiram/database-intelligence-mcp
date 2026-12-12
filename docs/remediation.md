# December 2026 review follow-up

The 11 December review covered commit `c66bc74`. These results come from local
verification on 12 December against disposable PostgreSQL 16. The original five
ratings were reviewer judgments with no scoring formula.

| Check | Review baseline | After changes |
| --- | --- | --- |
| Standalone unit tests | 666 passed | 681 passed |
| Full suite | 1,375 passed | 1,406 passed on each of Python 3.12 and 3.13 |
| Combined statement and branch coverage | 99.39% | 99.40% on both versions |
| MCP tools publishing output schemas | 5 of 28 | 28 of 28 |
| Lockfile and editable version | Stale at 0.1.0 | Lock check passed at 1.0.0 |
| Redundancy analysis, 2,000 tables with two indexes each | 1,092.81 ms reported | About 5 ms locally |

The benchmark measures only the Python analyzer. The local run used the index
factories in `tests/test_index_recommendations.py` and the median of seven batches
of ten calls. The two timings came from separate runs and exclude database I/O.

## Findings and checks

| Finding | Change and verification |
| --- | --- |
| P0-1 · Production login | Each connection verifies the dedicated reader. Tests cover role membership, column write grants and invalid CA files. The installed wheel connected with certificate verification enabled. |
| P0-2 · Payload size | PostgreSQL checks wide query values and plans before transfer. The server checks JSON and MCP result sizes. Tests cover a 2 MB value, UTF-8, escaping, pagination and reuse after rejection. |
| P0-3 · Error handling | Injected private markers stayed out of tool and resource errors, startup errors and captured logs. |
| P1-1 · SQL policy | Tests reject system relations and catalog casts and distinguish scoped common table expressions. The same schema checks apply across inspection tools. |
| P1-2 · Constraints | Restricted readers receive no constraint definitions on partially visible tables. Foreign keys also require visibility of the target. |
| P1-3 · Concurrency | Database handlers use the lifespan pool and background threads. A protocol test checks server status while the only worker is occupied. |
| P1-4 · Admission and timeouts | Tests cover rate limits, capacity during cancellation, pool and query deadlines, and recovery after a worker exits. |
| P2-1 · Index analysis | Candidates are grouped by schema and table before comparison. Cost still depends on the number of indexes per table. |
| P2-2 · Audit and monitoring | Detail queries use SQL limits or streaming. Tests check complete totals, a single relationship lookup across sections and early rejection of invalid mappings. Scoring skips sample queries. |
| P2-3 · Schema and partition support | The fixture exercises the literal schema name `pgsales`, a partitioned parent, its resource URI, statistics and child storage. |
| P2-4 · Builds and scans | Lock, dependency, wheel and container checks passed locally. Bandit and pip-audit reported no findings in their checked scope. Trivy found no fixable high or critical issues in the smoke image. |
| P3-1 · Types | mypy passed on 63 source files. Protocol tests check all object schemas and required fields for five common tools. Dynamic database rows retain flexible values. |
| P3-2 · Shared validation | Query limits and column permissions use shared helpers. The integration suite checks restricted column access. |
| P3-3 · Development setup | The repository includes an environment template, security policy, CA mounting example, documentation link and explicit asyncio fixture scope. |

## Reproducing the checks

Follow the [development setup](../README.md#development) with Docker running.
The [regression tests](../tests/test_hardening.py) cover the new controls.
The [CI workflow](../.github/workflows/ci.yml) lists the lint, type, audit and
image scan commands. GitHub-hosted execution and the availability of the repository's
private reporting form remain unverified.

## Deployment limits

Production expects a dedicated login with direct grants and no role memberships.
Review the [security policy](../SECURITY.md) and test the intended database grants,
extensions and row visibility before deployment. Complete summaries may still scan
all matching records. Response limits do not cap the work PostgreSQL performs.
Cancelled requests retain a worker slot until their underlying operation finishes.
