# Changelog

## v0.1.0

First CLI broadcast release: contact-list sending through Fonnte with a dry-run preview, consent gate, opt-out blocklist, resumable CSV logs, and Windows, Linux, and Termux support.

## New features

- **Contact list broadcast.** Send one message to every valid number in a CSV or TXT file, with normalization to international form, deduplication, and preflight reporting of invalid rows.
- **Dry-run preview.** Preview recipients, duplicates skipped, and blocked numbers without a token or any network call.
- **Consent and opt-out controls.** Contact-list sending requires `--have-consent`, and `--blocklist` skips opt-out numbers. Numbers are masked in terminal output.
- **Resumable result log.** Each finished recipient is flushed to a CSV log, and `--resume` continues an interrupted campaign.
- **Pacing and bounded retries.** Sequential sending with `--delay`, optional `--jitter`, and `--max-attempts` retries for retryable failures.

## Improvements

- **Modular engine.** The single script is now a thin CLI over a tested `broadcast` package, with the Fonnte transport injectable for offline tests.
- **Full legacy compatibility.** Single-number mode keeps `-n`, `-m`, `-c`, `-d`, and the `--nomor` alias.
- **Verified delivery pipeline.** A local verify script, pre-commit hook, CI test matrix with coverage, dependency audit, and weekly Dependabot alerts guard every push.

## Bug fixes

- **Safer response handling.** Non-JSON and error responses from Fonnte are classified cleanly instead of crashing or being miscounted.

## Breaking changes

- **Exit codes.** Runs now return `0` only when every recipient succeeded, `2` for partial failure, `1` for configuration or preflight errors, and `130` when interrupted. Migrate scripts that treated any success as exit `0`.
- **Default single-mode message.** The built-in message is now English. Pass `-m` explicitly to keep custom wording.
