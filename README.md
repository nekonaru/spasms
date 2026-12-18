<div align="center">
  <h1>Spasms: WhatsApp Broadcast CLI via Fonnte</h1>
  <p><b>Broadcast WhatsApp messages to consenting contacts, with safe pacing and dry-run previews.<br/>
  Lightweight, consent-first, and resumable after interruptions.</b></p>

  <a href="https://github.com/nekonaru/spasms/releases"><img src="https://img.shields.io/github/v/release/nekonaru/spasms?style=flat-square&color=blue" alt="Release" /></a>
  <a href="https://github.com/nekonaru/spasms/actions/workflows/ci.yml"><img src="https://github.com/nekonaru/spasms/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Platform-Windows%20Linux%20Termux-555555?style=flat-square" alt="Platform" />
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License" />
  <img src="https://img.shields.io/badge/Status-Active-brightgreen?style=flat-square" alt="Status" />
</div>

<br />

**English** | [Bahasa Indonesia](README.id.md)

> [!NOTE]
> Send only to numbers that agreed to receive your messages. Always run with `--dry-run` first to review the recipient count, then send with `--have-consent` and a `--log` file.

---

## Table of Contents

- [About](#about)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Configuration](#configuration)
- [Data Sources](#data-sources)
- [Project Structure](#project-structure)
- [Development](#development)
- [Testing](#testing)
- [Security](#security)
- [Continuous Integration](#continuous-integration)
- [FAQ](#faq)
- [Author](#author)
- [Disclaimer](#disclaimer)
- [License](#license)

---

## About

**Spasms** is a small command line tool that sends WhatsApp messages through a Fonnte account you control. It keeps the original single-number mode, and adds contact-list broadcasts with normalization, deduplication, an opt-out blocklist, safe pacing, and a resumable CSV result log. It runs the same way on Windows, Linux, and Android through Termux.

> _"One command to reach your consenting contacts, with a preview before anything is sent."_

---

## Features

### Broadcast Sending

| Feature | Description |
|---------|-------------|
| **Contact list broadcast** | Send one message to every valid number in a CSV or TXT contact file |
| **Single number mode** | The original mode: repeat one message to one number with `--count` and `--delay` |
| **Result log and resume** | Every finished recipient is flushed to a CSV log, and `--resume` skips numbers already marked OK |
| **Message templates** | With `--template`, `{nama}` and `{nomor}` are replaced per recipient, using the name column of your contact file |
| **Termux contact export** | `--export-termux-contacts` turns your Android contact list into a contacts CSV on Termux, for you to review before sending |

### Campaign Control

| Feature | Description |
|---------|-------------|
| **Message variants** | Repeat `-m` or use `--message-file`, then pick round-robin (default) or random per recipient |
| **Rate limiting** | `--rate-limit N` caps sends per minute by stretching the gap between recipients |
| **Send window** | `--window 09:00-17:00` waits outside the window, overnight windows like `22:00-06:00` work too |
| **Several files** | `--contacts` and `--blocklist` can be repeated and are merged with cross-file deduplication |
| **International numbers** | `--intl` also accepts numbers written with another country code |
| **Campaign report** | `--report FILE` writes a masked JSON summary with counts, duration, and failures |
| **Log summary** | `--status FILE` aggregates an existing log and shows the latest per-number status |
| **Config file** | `--config spasms.json` supplies defaults for long commands, and CLI flags always win |

### Safety Controls

| Feature | Description |
|---------|-------------|
| **Dry-run preview** | Shows normalized, deduplicated recipients with masked numbers, no token and no network calls |
| **Consent gate** | Contact-list sending requires the `--have-consent` flag |
| **Opt-out blocklist** | Numbers in a `--blocklist` file are skipped and counted before sending |
| **Pacing and retries** | Sequential sending with `--delay`, optional `--jitter`, and bounded `--max-attempts` retries |
| **Input limits** | Phone numbers, file sizes, message length, and numeric ranges are validated before sending |

### Compatibility

| Feature | Description |
|---------|-------------|
| **Windows, Linux, and Termux** | The same Python code and commands run on desktop and on Android through Termux |
| **Forgiving contact files** | UTF-8 with or without BOM, LF or CRLF lines, comments, and duplicate numbers are handled |
| **Legacy flags kept** | `-n`, `-m`, `-c`, `-d`, and `--nomor` from the original script still work |
| **Masked screen output** | Phone numbers are masked in terminal output and shown in full only in your private log file |

---

## Requirements

| Dependency | Minimum Version | Notes |
|------------|-----------------|-------|
| **Python** | 3.10 | Required on Windows, Linux, and in Termux |
| **requests** | 2.32 (`requirements.txt`) | The only runtime dependency, used for Fonnte API calls |
| **Fonnte account and token** | n/a | Supplied through the `FONTE_TOKEN` environment variable, see Configuration |
| **Termux:API app and `termux-api` package** | n/a | Optional, only for `--export-termux-contacts` on Android |
| **Git** | Any recent version | Optional, only needed to clone or update the source |

> [!TIP]
> If you only want to run Spasms, you do not need the test or CI tooling. Python, the `requests` package, and a Fonnte token are enough. The verification script is for development.

### Never used a terminal? Start here

<details>
<summary><b>How to open a terminal on Windows</b></summary>

1. Press the **Windows** key, type `PowerShell`, then press **Enter**
2. A blue window opens. That is where you type commands
3. Every `python ...` or `git ...` command in this guide is typed in that window, followed by **Enter**

</details>

<details>
<summary><b>How to open a terminal on Linux</b></summary>

1. Press **Ctrl+Alt+T** on most desktop environments
2. A terminal window opens. That is where you type commands
3. Every `python3 ...` or `git ...` command in this guide is typed in that window, followed by **Enter**

</details>

<details>
<summary><b>How to use Termux on Android</b></summary>

1. Install the Termux app (use the current build from GitHub or F-Droid)
2. Open Termux. The prompt shown in the app is your terminal
3. Every `python3 ...` or `pkg ...` command in this guide is typed there, followed by **Enter**

</details>

---

## Installation

### Option A: Install from PyPI (easiest)

```bash
python -m pip install spasms
spasms --version
```

Works the same on Windows, Linux, and Termux.

> [!IMPORTANT]
> Set your Fonnte token as an environment variable (see Configuration). Never paste a real token into a file, a commit, or a chat.

### Option B: Download the ZIP

1. Open the [repository page](https://github.com/nekonaru/spasms) on GitHub
2. Click the green **Code** button, choose **Download ZIP**, and extract it to a folder of your choice
3. Open a terminal in the extracted folder and install the one dependency:

```bash
python -m pip install -r requirements.txt
```

### Option C: Run from source (for development / to read or change the code)

#### 1. Get the project code

<details>
<summary><b>I have Git installed</b></summary>

```bash
git clone https://github.com/nekonaru/spasms.git
cd spasms
```

</details>

<details>
<summary><b>I don't have Git</b></summary>

1. Open the repository page on GitHub
2. Click the green **Code** button, choose **Download ZIP**
3. Extract the ZIP to a folder of your choice
4. In the terminal, go into the extracted folder, for example:

```bash
cd Downloads/spasms-main
```

</details>

#### 2. Install dependencies and verify

On Windows and Linux:

```bash
python -m pip install -r requirements.txt
python scripts/verify.py
```

On Android through Termux:

```bash
pkg update && pkg upgrade -y
pkg install -y python git
cd spasms
python3 -m pip install -r requirements.txt
python3 scripts/verify.py
```

> [!IMPORTANT]
> `scripts/verify.py` must print **VERIFY: PASS** before you send anything. On Windows, use `python` where the commands above say `python3`.

#### 3. Smoke run the code

```bash
python3 spam_sms.py --help
python3 spam_sms.py -n 081234567890 --dry-run
```

---

## Usage

### First launch

1. Copy `examples/contacts.example.csv` to `contacts.csv` and replace the dummy numbers with your consenting contacts
2. Set your Fonnte token in the environment (see Configuration)
3. Preview the campaign with `--dry-run` and check the recipient count, duplicates skipped, and blocked numbers
4. Send for real with `--have-consent` and a `--log` file, so the run can be resumed if it stops

> [!NOTE]
> Retry attempts can deliver a message twice when a request times out after Fonnte already accepted it. Keep `--max-attempts` at 1 unless you accept that risk.

### Everyday use

- **Broadcast to a contact list:** `python3 spam_sms.py --contacts contacts.csv --have-consent -m "Hello" -d 2 --log hasil.csv`
- **Resume an interrupted broadcast:** add `--resume` to the same command with the same `--log` file
- **Test on a small subset first:** add `--limit 10` to send to the first 10 recipients only
- **Skip opt-out numbers:** add `--blocklist blocklist.txt` (same CSV or TXT format as contacts)
- **Personalize each message:** add `--template` and use `{nama}` or `{nomor}` in `-m`, for example `-m "Halo {nama}, jadwal kamu besok jam 9" --template`
- **Start from your phone contacts (Termux):** `python3 spam_sms.py --export-termux-contacts kontak.csv`, review the file, then use it with `--contacts`
- **Vary the wording:** `-m "Pagi" -m "Siang"` alternates variants, or `--message-file pesan.txt --variant-mode random`
- **Tune for a longer campaign:** add `--rate-limit 20 --window 09:00-17:00 --report laporan.json`
- **Review an old log:** `python3 spam_sms.py --status hasil.csv`
- **Original single-number mode:** `python3 spam_sms.py -n 081234567890 -m "hello" -c 5 -d 3`

Exit codes: `0` means every recipient succeeded, `2` means the campaign ran but at least one recipient failed, `1` means a configuration or preflight error stopped the run before sending, and `130` means you interrupted the run with Ctrl+C.

---

## Configuration

| Variable | Required | Notes |
|----------|----------|-------|
| `FONTE_TOKEN` | Yes, for sending | Your Fonnte API token from the Fonnte dashboard. Not needed for `--dry-run` |
| `FONNTE_TOKEN` | No | Accepted as an alias when `FONTE_TOKEN` is empty |

On Windows PowerShell:

```powershell
$env:FONTE_TOKEN = "your-token"
```

On Linux and in Termux:

```bash
export FONTE_TOKEN="your-token"
```

> [!NOTE]
> A token set this way lasts only for the current terminal session. Open a new terminal and set it again. Numbers that look wrong are rejected at preflight: Indonesian mobile numbers are accepted in national (`08...`), bare (`8...`), or international (`62...`, `+62...`) form, and letters or annotations inside a number field are rejected rather than merged into the number. With `--intl`, numbers written with another country code (such as `+44...`) are accepted too.

Input limits keep a bad file from freezing the tool: contact files up to 10 MB, 20,000 lines, 4,096 characters per line, and 10,000 numbers, plus messages up to 10,000 characters.

### Config file

Pass `--config spasms.json` to stop retyping long flags. CLI flags always win over file values. Consent, dry-run, resume, and the standalone actions are never read from a file.

```json
{
  "contacts": ["contacts.csv"],
  "blocklist": ["blocklist.txt"],
  "template": true,
  "delay": 3,
  "rate_limit": 20,
  "window": "09:00-17:00",
  "log": "hasil.csv"
}
```

---

## Data Sources

Spasms sends messages only through your own Fonnte account:

| Purpose | Source |
|---------|--------|
| Message delivery | Fonnte API at `https://api.fonnte.com/send` |

> [!NOTE]
> Every send uses your Fonnte device and quota under your Fonnte account terms. Review the recipient count in `--dry-run` output before a large broadcast.

---

## Project Structure

```
spasms/
├── spam_sms.py                       # CLI entry point, single and broadcast modes
├── broadcast/
│   ├── __init__.py                   # package version
│   ├── contacts.py                   # contact loading, normalization, blocklist
│   ├── fonnte.py                     # Fonnte API client with injectable transport
│   ├── sender.py                     # sequential campaign sender with pacing
│   ├── report.py                     # CSV result log and resume loading
│   ├── templating.py                 # {nama} and {nomor} rendering per recipient
│   ├── scheduler.py                  # send window parsing and waiting math
│   ├── termux.py                     # Android contact export through Termux
│   └── models.py                     # shared dataclasses
├── tests/                            # unit tests, no network calls
├── scripts/
│   └── verify.py                     # byte-compile, tests, and dash scan
├── .githooks/
│   └── pre-commit                    # runs scripts/verify.py before every commit
├── .github/
│   ├── workflows/
│   │   └── ci.yml                    # CI: tests with coverage, dependency audit
│   └── dependabot.yml                # weekly pip and actions update alerts
├── examples/
│   ├── contacts.example.csv          # dummy contact file for format reference
│   ├── blocklist.example.txt         # dummy opt-out file for format reference
│   └── config.example.json           # dummy config file for format reference
├── pyproject.toml
├── requirements.txt
├── LICENSE
├── README.md                         # main documentation (English)
└── README.id.md                      # documentation (Bahasa Indonesia)
```

---

## Development

### Before every push

1. Create a feature branch from `main`, for example `feat/my-change`
2. Run `python3 scripts/verify.py` and confirm it prints **VERIFY: PASS**
3. Commit with the format `type: short description` (for example `feat: add retry backoff`), one logical change per commit
4. Push the branch and, for pull requests, let CI judge the result. Verify the push with `git log origin/<branch> --oneline -1`

### Adding a test

1. Create or extend a file in `tests/`, following the existing `test_<area>.py` naming
2. Fake the network: use a fake transport for the Fonnte client or a fake client for the CLI, never real API calls
3. Run `python3 -m unittest discover -s tests -v` and confirm the full suite passes

> [!WARNING]
> Contact files, blocklist files, and result logs contain full phone numbers. They are gitignored on purpose. Never commit them, and never edit generated log output by hand to fake a resume.

---

## Testing

Verification before every push. All three checks must be clean:

```bash
python3 scripts/verify.py
python3 -m unittest discover -s tests -v
python3 spam_sms.py --help
```

| Check | Requirement |
|-------|-------------|
| `python3 scripts/verify.py` | Must print **VERIFY: PASS** (byte-compile clean, tests pass, no em dash or en dash) |
| `python3 -m unittest discover -s tests -v` | Must pass the full suite (150 tests, no external network calls) |
| `python3 spam_sms.py --help` | Must print usage and exit cleanly, this is the smoke test |

Lint configuration: byte-compilation through `scripts/verify.py` is the enforced syntax check. No separate linter is pinned in this repository.

---

## Security

Spasms reads its Fonnte token only from environment variables and never prints it or writes it to the result log. Files matching `contacts*.csv`, `blocklist*.txt`, `hasil*.csv`, `results*.csv`, `*-log.csv`, and `*.log` are gitignored because they contain phone numbers, so keep any other data file private too. On POSIX the result log is created with owner-only permissions (0600). Sending uses HTTPS through `requests` with TLS verification left on, a timeout on every request, validated numeric ranges, and no shell commands built from input. Dependencies are audited in CI, and Dependabot opens update pull requests weekly.

> [!NOTE]
> To report a vulnerability privately, follow the route in [`SECURITY.md`](SECURITY.md). Do not open a public issue containing tokens or phone numbers.

---

## Continuous Integration

| Workflow | Purpose |
|----------|---------|
| `ci.yml` | Byte-compile and dash scan, test suite with coverage (at least 80%) on Python 3.10 to 3.13, and a `pip-audit` dependency audit |
| `publish.yml` | Manual PyPI publish with trusted publishing, runs only after the one-time PyPI setup |

Dependabot checks `requirements.txt` and GitHub Actions for updates every week.

---

## FAQ

<details>
<summary><b>Who can I send to?</b></summary>

Only numbers that are yours or that agreed to receive your messages. Contact-list mode enforces this with the `--have-consent` flag, and `--blocklist` lets recipients opt out. The tool cannot verify consent in the real world, so the responsibility stays with you.

</details>

<details>
<summary><b>Why does the contact list need --have-consent but single mode does not?</b></summary>

Single-number mode is the original behavior, built for your own number or one agreed recipient. A list implies a campaign, so sending requires your explicit confirmation flag plus a `--dry-run` preview habit.

</details>

<details>
<summary><b>What happens if a Termux session stops mid-broadcast?</b></summary>

Every finished recipient is already flushed to the `--log` file. Reconnect, set the token again, and rerun the same command with `--resume`. For long runs you can optionally install `termux-api` plus the Termux:API app and run `termux-wake-lock` before sending, then `termux-wake-unlock` after.

</details>

<details>
<summary><b>Can a retry send the same message twice?</b></summary>

Yes. If a request times out after Fonnte accepted it, the outcome is unknown and a retry can duplicate the message. The default `--max-attempts 1` avoids this. Raise it only when a duplicate is acceptable.

</details>

<details>
<summary><b>How do I personalize each message?</b></summary>

Add `--template` and write `{nama}` or `{nomor}` in your message. The name comes from a `nama` or `name` column in your contact CSV; without a name, `{nama}` becomes empty. The preview shows the rendered example with the number masked.

</details>

<details>
<summary><b>Why are some numbers rejected?</b></summary>

Only Indonesian mobile numbers are accepted, after normalization from `08...`, `8...`, `62...`, or `+62...` forms. Landlines and foreign numbers are rejected at preflight with the line number, before anything is sent.

</details>

<details>
<summary><b>My token works on Windows but not in Termux. Why?</b></summary>

Each terminal has its own environment. PowerShell uses `$env:FONTE_TOKEN = "..."`, while Linux and Termux use `export FONTE_TOKEN="..."`, and the value lasts only for that session.

</details>

---

## Author

<div align="center">

| [![Nicolas Dwi Dharma](https://github.com/nekonaru.png?size=100)](https://github.com/nekonaru) |
|:---:|
| **Nicolas Dwi Dharma** |
| [github.com/nekonaru](https://github.com/nekonaru) |

</div>

---

## Disclaimer

Spasms is an independent open-source project and is not affiliated with, endorsed by, or sponsored by Fonnte, WhatsApp, or Meta. You are responsible for consent, message content, and compliance with applicable law and the terms of Fonnte and WhatsApp. Every send uses your own Fonnte account and quota.

---

## License

Distributed under the **MIT License**. See [`LICENSE`](LICENSE) for more information.
