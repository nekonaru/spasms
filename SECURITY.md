# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
| < 0.1.0 | No        |

## Reporting a vulnerability

Report vulnerabilities privately through GitHub Private Vulnerability Reporting at <https://github.com/nekonaru/spasms/security/advisories/new>. Do not open a public issue for a suspected vulnerability.

Include in your report:

- Affected version and platform (Windows, Linux, or Termux), with the Python version
- Steps to reproduce, and the impact you observed
- No real tokens, phone numbers, or private contact files. Use dummy values and masked numbers

## Response targets

- **Acknowledgement:** within 7 days
- **Fix or mitigation:** within 30 days for most reports, faster for issues that expose tokens or allow sending without consent checks

Confirmed issues are fixed in a patch release, described in the changelog and release notes, and credited to the reporter when they agree.

## Handling notes

- The Fonnte token is read from environment variables only and is never printed or logged. If you ever commit or share a real token, revoke and rotate it in the Fonnte dashboard immediately. Deleting the file is not enough.
- Contact, blocklist, and result log files contain phone numbers. The patterns `contacts*.csv`, `blocklist*.txt`, `hasil*.csv`, `results*.csv`, `*-log.csv`, and `*.log` are gitignored, so name your data files to match or keep them out of the repository yourself.
