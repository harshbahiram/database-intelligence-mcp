# Security Policy

## Security Overview

Database Intelligence MCP provides read-only PostgreSQL inspection, analysis, and auditing through the Model Context Protocol.

The project follows a defense-in-depth security architecture that combines application-level SQL validation with PostgreSQL access controls.

## Supported Versions

Security maintenance currently focuses on the latest development version.

## Security Controls

- Restricted PostgreSQL reader role.
- Read-only database transactions.
- SQL statement validation using SQLGlot.
- Restricted SQL function execution.
- Multiple-statement query rejection.
- Schema, table, and column-level permissions.
- Statement and lock timeouts.
- Connection pool acquisition limits.
- Query result row limits.
- Sanitized MCP tool exception responses.
- Environment-based credential configuration.
- Automated security regression testing.

## Reporting a Vulnerability

Contact the repository maintainer privately through [GitHub vulnerability reporting](https://github.com/harshbahiram/database-intelligence-mcp/security/advisories/new).

Include:

- Vulnerability description.
- Affected component.
- Steps to reproduce.
- Potential security impact.
- Suggested remediation, if available.

Do not include production credentials, confidential records, or personal information.

Avoid publicly disclosing exploitable vulnerabilities before they have been reviewed.

## Deployment Responsibilities

Database administrators must configure a dedicated least-privilege PostgreSQL role.

The MCP server must not connect using a superuser, database owner, or unrestricted administrative account.

Production credentials must be stored securely and must never be committed to version control.

## Known Limitations

- SQL validation is a defense-in-depth control, not a complete SQL sandbox.
- Read-only transactions do not eliminate every possible side effect of database functions or extensions.
- Database metadata may contain sensitive information.
- Byte limits and deadlines bound client results. PostgreSQL may perform substantial work to compute those results.
- Database administrators remain responsible for permissions, row-level security, and trusted database objects.

The project requires further security review before deployment in sensitive or untrusted production environments.