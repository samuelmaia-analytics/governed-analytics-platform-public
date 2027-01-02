# Security

[Português](SECURITY.md)

Personal portfolio project. Fixes are made only to the current version of `main`.

## How to report a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/security/advisories/new). Do not open a public issue.

Describe the affected file or function, how to reproduce the problem and what it allows. Do not send passwords, tokens or real personal data. There is no guaranteed response time and no reward.

## What already protects the project

- **Changes to `main`:** only through pull requests, with tests, lint, security, policy and publication checks passing. Force pushes and branch deletion are blocked.
- **Secrets and libraries:** every pull request runs Gitleaks and `pip-audit` ([`security_check.py`](scripts/security_check.py)).
- **API:** requires a Bearer token. If the server has no token configured, protected routes do not respond ([tests](tests/test_api.py)).
- **Identifiers:** published codes use HMAC-SHA-256 and cannot be recomputed without the key ([tests](tests/test_pseudonymization.py)).
- **On GitHub:** CodeQL, secret scanning with push protection and alerts for vulnerable libraries are enabled.

## Known limits

- Python code that imports the internal functions can bypass the Publication Gate. The Gate protects the workflow; it does not replace access control.
- Published data is pseudonymized, not anonymous. Dates and values combined may still allow re-identification.
- The Snowflake query filter only reads the command text. The role in use must also be restricted to read access.

Checked on January 2, 2027.
