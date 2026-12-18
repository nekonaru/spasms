# Changelog

## v0.3.1

Privacy and test release: owner-only log permissions and a real HTTP transport test.

## Bug fixes

- **Owner-only log files.** On POSIX the result log is set to mode 0600 because it holds phone numbers, so other users on the same machine cannot read it.

## Improvements

- **Transport integration test.** The real requests transport is now exercised against a local HTTP server, verifying the Authorization header, form encoding, and response parsing without mocking.
- **Published on PyPI.** Install with `pip install spasms`, verified in a clean environment.

## v0.3.0

Config file release: reusable defaults for long commands, plus a coverage pass that leaves the suite at 147 tests.

## New features

- **Config file.** `--config spasms.json` supplies defaults for contacts, blocklist, messages, templates, international numbers, delay, jitter, rate limit, window, retries, timeout, log, limit, and variant mode.
- **CLI flags always win.** A value given on the command line overrides the file, and unknown keys are rejected with a clear error.
- **Consent is never a config key.** `--have-consent`, dry-run, resume, and the standalone actions cannot be set from a file, so consent stays a per-run decision.

## Improvements

- **Coverage at 98 percent.** The remaining CLI error branches, Termux export paths, status summaries, and limit boundaries now have tests.
- **Dead code removed.** An unused file-size helper was deleted.

## v0.2.1

Hardening release: more robust API responses, a wider dash guard, and a larger test suite.

## Improvements

- **Transient HTTP errors retried.** 408, 425, and 429 responses are retried like 5xx, and any 2xx response with `status: true` counts as success.
- **Defensive response handling.** A missing response body or unreadable text from the API fails safely instead of crashing.
- **Wider dash guard.** The verify script now scans every UTF-8 text file, including extensionless ones like `LICENSE`.
- **Larger test suite.** The suite grew from 113 to 128 tests, covering CLI error paths, aliases, retry exhaustion, input limits, and log flushing.

## v0.2.0

Campaign toolkit release: international numbers, several contact files, message variants, rate limiting, send windows, JSON reports, and log summaries.

## New features

- **International numbers.** `--intl` also accepts numbers written with another country code, while Indonesian numbers keep their existing normalization.
- **Several contact and blocklist files.** `--contacts` and `--blocklist` can be repeated and are merged with cross-file deduplication.
- **Message variants.** Repeat `-m` or use `--message-file`, and each recipient gets the next variant round-robin, or a random one with `--variant-mode random`.
- **Rate limiting and send windows.** `--rate-limit N` caps sends per minute, and `--window HH:MM-HH:MM` waits outside the window, including overnight windows.
- **Campaign report.** `--report FILE` writes a masked JSON summary with counts, duration, and failures, safe to share.
- **Log summary.** `--status FILE` aggregates an existing result log and shows the latest status per number.
- **Retry-After support.** When the API asks to slow down, the retry waits as long as it asks (capped at one hour).

## Improvements

- **Timestamped logs.** Each result row carries an ISO timestamp, and older logs still resume because columns are read by name.

## v0.1.0

First CLI broadcast release: contact-list sending through Fonnte with a dry-run preview, consent gate, opt-out blocklist, resumable CSV logs, and Windows, Linux, and Termux support.

## New features

- **Contact list broadcast.** Send one message to every valid number in a CSV or TXT file, with normalization to international form, deduplication, and preflight reporting of invalid rows.
- **Dry-run preview.** Preview recipients, duplicates skipped, and blocked numbers without a token or any network call.
- **Consent and opt-out controls.** Contact-list sending requires `--have-consent`, and `--blocklist` skips opt-out numbers. Numbers are masked in terminal output.
- **Resumable result log.** Each finished recipient is flushed to a CSV log, and `--resume` continues an interrupted campaign.
- **Pacing and bounded retries.** Sequential sending with `--delay`, optional `--jitter`, and `--max-attempts` retries for retryable failures.
- **Message templates.** `--template` replaces `{nama}` and `{nomor}` per recipient, using the name column of the contact file.
- **Termux contact export.** `--export-termux-contacts` writes the Android contact list as a contacts CSV on Termux, for review before sending.

## Improvements

- **Modular engine.** The single script is now a thin CLI over a tested `broadcast` package, with the Fonnte transport injectable for offline tests.
- **Full legacy compatibility.** Single-number mode keeps `-n`, `-m`, `-c`, `-d`, and the `--nomor` alias.
- **Verified delivery pipeline.** A local verify script, pre-commit hook, CI test matrix with coverage, dependency audit, and weekly Dependabot alerts guard every push.
- **Hardened input parsing.** The number column is found by header name in comma, semicolon, or tab files, annotated numbers are rejected instead of merged into a wrong recipient, and file, line, and count limits are enforced.

## Bug fixes

- **Safer response handling.** Non-JSON and error responses from Fonnte are classified cleanly instead of crashing or being miscounted, and token text or terminal control characters in API details are scrubbed.
- **Log integrity.** A new campaign truncates the log instead of appending a second header, and appends repair a missing trailing newline, so resume never skips or repeats a recipient by accident.
- **Clean exit codes.** Usage errors exit 1 like other configuration errors, unreadable log paths fail with a clear message, and exit 2 only means a partial send.

## Breaking changes

- **Exit codes.** Runs now return `0` only when every recipient succeeded, `2` for partial failure, `1` for configuration or preflight errors, and `130` when interrupted. Migrate scripts that treated any success as exit `0`.
- **Default single-mode message.** The built-in message is now English. Pass `-m` explicitly to keep custom wording.
