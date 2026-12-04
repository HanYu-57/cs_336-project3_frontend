# CS336 Project 3 — Natural Language Database Interface

## Overview

This project aims to provide natural-language access to the normalized 2017 New Jersey HMDA database developed in Project 2. The remote query runner and local Ollama/Paramiko client have passed end-to-end testing on native macOS. Linux container bootstrap passed; inference did not.

## Current status

- `ilab_script.py`: implemented and tested on Rutgers iLab1.
- `requirements.txt`: dependencies for the iLab query runner and local client (separate local requirements file).
- `database_llm.py`, schema and summarization prompts, and SSH orchestration: implemented and verified on native macOS (3/3 professor examples).
- Default local model: `nemotron-3-nano:4b`, selected through internal SQL benchmarking. Broader unseen-question accuracy remains unverified.

## Quick start for teammates

1. Use Python 3 with venv support on macOS or Linux, and ensure your Rutgers NetID has iLab and project database access.
2. Ensure the selected iLab host key is already trusted in `~/.ssh/known_hosts`. On a new machine, connect once using `ssh NETID@ilab1.cs.rutgers.edu` and verify the fingerprint before accepting it.
3. Extract the project into a clean directory (do not copy a virtual environment from another OS).
4. Run `python3 start.py --debug` and enter your own NetID and password. The launcher uses one Paramiko connection for remote setup and queries. No password is stored.
5. Enter a natural-language question; type `exit` to quit. Use `python3 start.py --setup-only` to check provisioning without running inference.

Native macOS is the verified demonstration environment. Ollama installation may require Homebrew on macOS or administrator privileges on Linux. See the testing notes below for the Linux inference limitation.

## Architecture

```text
Local computer
  User question -> Local LLM -> SQL extraction
                               |
                              SSH
                               v
Rutgers iLab: ilab_script.py -> PostgreSQL
                               |
                         Table / JSON result
                               v
Local computer: LLM -> English answer
```

## Installation on iLab

Tested with Python 3.12.3 on `ilab1.cs.rutgers.edu`.

Copy `ilab_script.py` and `requirements.txt` into the same project directory on iLab, then run:

```bash
cd ~/cs336/project3
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The installed distribution is `psycopg2-binary`; the Python import is `psycopg2`.

## Database configuration

The runner connects to `postgres.cs.rutgers.edu`. By default, the PostgreSQL username and database name are the current operating-system username. Override them with `PGUSER` and `PGDATABASE`, or with `--user` and `--dbname`.

Authentication uses PostgreSQL/libpq configuration. If a password is required, use an approved authentication method such as a protected `.pgpass` file (permissions `0600`). Never commit passwords or authentication files. The current runner does not implement an interactive password prompt.

## Usage

```bash
python ilab_script.py "SELECT 1;"
python ilab_script.py "SELECT COUNT(*) FROM application;"
python ilab_script.py --json "SELECT COUNT(*) FROM application;"
printf '%s\n' 'SELECT COUNT(*) FROM application;' | python ilab_script.py --json
```

For non-interactive SSH execution, the virtual environment can be invoked directly without activation:

```bash
ssh YOUR_NETID@ilab1.cs.rutgers.edu '~/cs336/project3/.venv/bin/python ~/cs336/project3/ilab_script.py --json' <<'SQL'
SELECT COUNT(*) FROM application;
SQL
```

The default output is a formatted table. JSON mode returns `ok`, `columns`, `rows`, and `row_count` on success; database errors return `ok: false`, `error`, and `sqlstate`. PostgreSQL decimal values are serialized as strings to preserve precision. SQL NULL values appear as `NULL` in tables and `null` in JSON. Successful execution exits with status 0; handled query errors exit with status 1.

## Verified integration tests

Executed on iLab1 on December 3, 2026, against the project database.

| Test | Observed result |
|---|---|
| `SELECT 1;` | 1 |
| Total applications | 349,563 |
| Loan amount greater than applicant income | 260,878 |
| Average owner-occupied applicant income (thousands of USD) | 159.5787796617714156 |
| Most common recorded denial reason | Debt-to-income ratio |
| Frequency of most common recorded denial reason | 11,821 |
| JSON output | Pass |

### Reference SQL

```sql
SELECT COUNT(*) FROM application
WHERE loan_amount_000s > applicant_income_000s;

SELECT AVG(applicant_income_000s) FROM application
WHERE owner_occupancy = 1;

SELECT d.denial_reason_name, COUNT(*) AS frequency
FROM application_denial_reason r
JOIN denial_reason_codebook d ON r.denial_reason = d.denial_reason
GROUP BY d.denial_reason_name
ORDER BY frequency DESC
LIMIT 1;
```

These tests validate the database runner, not end-to-end LLM accuracy.

## Safety and limitations

The runner requests read-only transactions, sets a 10-second connection timeout and a 30-second statement timeout, and closes the connection after execution. It is not a full SQL parser or sandbox. It currently fetches all returned rows into memory; large result sets should be bounded in the future. Use trusted SELECT queries and appropriately restricted database credentials. The observed database count is 349,563; the earlier source count was reported as 349,564, and the one-row difference has not been investigated.

## Team and contributions

- Team members: [Complete before submission]
- Individual contributions: [Complete before submission]
- Challenges: initial model benchmark exposed reasoning-token exhaustion and SQL extraction issues; the database runner has now passed its initial integration tests.
- Interesting findings: SQL extraction success is not equivalent to semantic correctness. Model selection prioritizes correctness rather than latency.
- Extra credit: [Document only features actually implemented before submission]

## Final submission checklist

- [x] Implement local LLM and SSH integration (initial live test passed).
- [ ] Include schema/SQL scripts and both prompt files.
- [ ] Verify end-to-end answers against PostgreSQL.
- [ ] Record demonstration video with three successful natural-language queries.
- [ ] Complete team contributions and dependency/run instructions.
- [ ] Include full AI chat transcripts and citations for reused code.

## References and AI assistance

- Psycopg documentation: https://www.psycopg.org/docs/
- PostgreSQL documentation: https://www.postgresql.org/docs/
- Python virtual environments: https://docs.python.org/3/library/venv.html
- ChatGPT assisted with model benchmarking, query runner implementation, and this README. Include the full relevant conversation transcripts with the final submission. Documentation links above are reference resources, not claims that code was copied from them.

## Local client setup

Keep `database_llm.py`, `sql_prompt.txt`, `summary_prompt.txt`, and `requirements-local.txt` together on your computer. Install Ollama separately, then run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-local.txt
ollama pull nemotron-3-nano:4b
ssh YOUR_NETID@ilab1.cs.rutgers.edu
# Verify the server host key through a trusted source, then exit SSH.
python database_llm.py --debug
```

Ollama must be running. The client uses its HTTP API through Python urllib. It prompts for the NetID and hidden password once, checks known SSH host keys, and sends SQL via stdin to the remote script over a persistent Paramiko connection. Type `exit` to quit. Use `--remote-dir` for a different absolute remote installation path, `--model` to select another installed model, and `--retries 0` to disable retries. The default generation settings are 8192 context tokens and 2048 output tokens.

SQL extraction uses sqlparse to require one SELECT statement; it is not a security sandbox. Remote read-only transactions remain necessary. Up to two retries handle extraction and database errors, not logically incorrect successful queries. The summarizer receives at most 50 rows and a truncation flag; the remote runner still fetches all rows. Prompt INSERT examples are illustrative, not verified database rows; replace with actual examples before submission. Initial live testing confirmed Ollama inference, SSH authentication, remote SQL execution and JSON transport. A question split across two input lines produced an incorrect SQL answer (349,409 instead of the reference 260,878). The first complete professor-provided question subsequently passed end to end; broader accuracy remains unverified.

References: https://docs.paramiko.org/ ; https://docs.ollama.com/api/generate ; https://sqlparse.readthedocs.io/ ; https://docs.python.org/3/library/getpass.html . ChatGPT generated the local client and prompts.

### Terminal input fix

The local client imports Python readline when available to enable arrow-key editing. Restart the client after updating. Enter each question on a single logical input line; terminal visual wrapping is fine. The updated client ran successfully on the user’s Mac; arrow-key behavior has not been explicitly confirmed. No additional pip dependency is required on standard macOS/Linux Python builds.

### End-to-end test 1 (2026-12-03)

- Model: `nemotron-3-nano:4b` via Ollama.
- Question: How many mortgages have a loan value greater than the applicant income?
- Generated SQL: `SELECT COUNT(DISTINCT application_id) FROM application WHERE loan_amount_000s > applicant_income_000s;`
- PostgreSQL result: 260878; reference: 260878.
- English answer correctly reported 260,878 mortgages.
- Status: PASS. Two remaining professor-provided questions await end-to-end testing.
- A separate incomplete question returned 349409 non-null loan amounts; it is not counted as a test of the complete question.

### End-to-end tests 2 and 3 (2026-12-03)

- Test 2 PASS: owner occupancy = 1, AVG(applicant_income_000s) = 159.5787796617714156; English answer $159,578.78.
- Test 3 FAIL: all three attempts referenced nonexistent application.denial_reason. Reference result for recorded denial reasons: Debt-to-income ratio, 11821.
- Baseline: 2/3 correct. Added explicit join paths and slot-index semantics to the SQL prompt, revised retry instructions and enabled database error logging in debug mode. Retest all three questions; revised model accuracy is not yet verified. No new dependencies.

### Revised prompt retest (2026-12-03)

- Test 3 PASS on the first attempt with `nemotron-3-nano:4b`.
- Generated SQL: `SELECT denial_reason_name, COUNT(*) FROM application_denial_reason ad JOIN denial_reason_codebook dr ON ad.denial_reason = dr.denial_reason GROUP BY denial_reason_name ORDER BY COUNT(*) DESC LIMIT 1;`
- PostgreSQL returned `Debt-to-income ratio`, 11821, matching the reference result. The English answer correctly identified the reason, but omitted the optional frequency.
- All three professor-provided example questions have now passed across the two prompt versions. Tests 1 and 2 still need regression testing with the revised prompt before claiming 3/3 on the current version.
- No code or dependency changes were required for this milestone. Broader unseen-question accuracy remains unverified.

### Full regression test (2026-12-03)

All three professor-provided example questions passed in one live session using the revised prompt and `nemotron-3-nano:4b`. Each succeeded on the first SQL attempt, with no database errors or retries.

| Question | PostgreSQL result | English answer | Status |
| --- | --- | --- | --- |
| Most common loan denial reason | Debt-to-income ratio, 11821 | Debt-to-income ratio | PASS |
| Average income of owner occupied applications | 159.5787796617714156 (thousands of USD) | $159,578.78 | PASS |
| Loan value greater than applicant income | 260878 | 260,878 mortgages | PASS |

The generated queries matched the reference results. This establishes 3/3 accuracy on the supplied examples, not on unseen questions. Successful automatic recovery from an SQL error, broader accuracy, and frontend features remain to be tested. No source code or dependency changes were needed. The denial-reason summary omitted the optional count, but correctly answered the question.

## Historical bootstrap development notes (superseded)

On macOS or Linux, from the extracted project directory run `python3 start.py --debug`.
The launcher uses only the standard library. It checks SSH/SCP and project files,
creates the local `.venv` if missing, checks/installs `requirements-local.txt`,
checks Ollama and starts its local server if necessary, and pulls the selected model
if missing. Automatic Ollama installation requires consent and Homebrew on macOS
or curl on Linux; otherwise install from https://ollama.com/download.
It authenticates via OpenSSH, creates `~/cs336/project3` remotely, uploads a missing
`ilab_script.py` and the remote requirements file via SCP, creates the remote venv
if needed, checks/installs dependencies and tests `SELECT 1;` through the runner.
Existing remote scripts are retained. It then launches the local client using the
venv Python directly (equivalent to activation for the child process). OpenSSH
setup and the Paramiko application authenticate separately; passwords are not stored.
The Ollama server started by the launcher remains running after exit.
Use `--setup-only` to provision without launching, `--user NETID`, `--host HOST`,
or `--model MODEL` to override defaults. First-time SSH host-key verification may
require interactive confirmation; verify the fingerprint independently. Database
access must already be provisioned for the NetID. No database import is performed.
The bootstrap has been syntax-checked but not tested against live iLab or macOS.

### SSH fail-fast startup
Remote setup now runs before local installation. The launcher explicitly enables interactive authentication for its private OpenSSH master, checks the master before remote operations, and stops on connection failure. It closes only its own private control socket, not unrelated SSH sessions. Live macOS/iLab retesting is pending. Requirements are unchanged.

### Bootstrap SSH compatibility fix
OpenSSH multiplexing was rejected by iLab during live testing. The launcher now explicitly disables ControlMaster and ControlPath, permits interactive password authentication, and stops on any failed SSH/SCP operation. Three independent remote operations may require three passwords, followed by the application login. Existing remote scripts are retained. Live retest pending.

## Current launcher: single-password Paramiko setup

This supersedes previous OpenSSH/SCP launcher instructions. Run `python3 start.py --debug` (or `--setup-only`). The launcher creates the local `.venv`, re-executes inside it, installs/checks local requirements, and prompts once using getpass. It uses the same authenticated Paramiko client for SFTP deployment, remote venv/dependency setup, SELECT 1 smoke test, and interactive SQL execution. Existing remote ilab_script.py is preserved. No password file or external SSH/SCP command is used. Known host verification remains enabled; on a new machine verify the iLab host key through a trusted source before adding it to known_hosts. Any setup error stops startup. Standalone database_llm.py remains supported. Requirements unchanged. Syntax and CLI checks performed; live SFTP and single-connection deployment pending.

### Live bootstrap verification (December 3, 2026)

PASS on macOS ARM64 from a freshly extracted project directory without a local
virtual environment. `python start.py` created `.venv`, installed Paramiko 4.0.0
and sqlparse 0.6.1 with their dependencies, and pip reported no broken requirements.
One password prompt authenticated the shared SSH connection. Remote file checks,
remote environment checks, PostgreSQL smoke test, Ollama/model readiness and
interactive application launch all completed successfully. The question "What is
the most common loan denial reason?" returned "Debt-to-income ratio."
This supersedes the pending live-test status above. The log does not establish
that missing remote files were uploaded, that a new remote venv was created, or
that Ollama was installed from scratch; those branches remain unverified.
No source or dependency changes were required for this milestone.

### SSH prerequisite and clean Linux container testing

The launcher deliberately requires a previously trusted iLab SSH host key in
`~/.ssh/known_hosts`. Rutgers users who have already connected to the selected
host may already satisfy this prerequisite. On a fresh machine or container,
run `ssh NETID@ilab1.cs.rutgers.edu` once (install the OpenSSH client if needed),
verify the displayed fingerprint against a trusted Rutgers source or an existing
trusted key, accept it only if verified, and exit. Then run `python3 start.py`.
Use the actual selected hostname if overriding the default. Unknown or changed
host keys are rejected; the launcher does not automatically accept them.

Initial clean Linux container testing reached Paramiko authentication but stopped because
`ilab1.cs.rutgers.edu` was absent from known_hosts. An earlier venv creation
attempt also failed in a mounted project directory, possibly because of an
existing macOS venv. Use a clean copy of the source files without `.venv` when
switching operating systems. See the final container test results below.
No source code or dependency changes were made for this documentation update.

### Ollama Linux installer prerequisites

Container testing reached the Ollama installer, which failed because zstd was
missing. The launcher now checks installer tools and CA certificates before
installation, and installs missing prerequisites using apt-get, dnf or pacman
(on supported Linux distributions). Root containers do not need sudo; other
users need sudo privileges or must install system packages manually. The
existing Ollama installation confirmation covers this prerequisite step.
macOS continues to use Homebrew when Ollama is absent. Python requirements
are unchanged. Linux package installation subsequently passed; see final results below.


### Final Linux container bootstrap test (December 3, 2026)

Testing was stopped after successful provisioning and an unsuccessful inference attempt. Results are based on the live terminal output supplied by the developer.

| Component | Native macOS | Linux container |
| --- | --- | --- |
| Local venv and Python dependencies | PASS | PASS |
| Single-password Paramiko authentication | PASS | PASS |
| SFTP and remote environment checks | PASS | PASS |
| PostgreSQL SELECT 1 smoke test | PASS | PASS |
| Ollama installation | Preinstalled | PASS |
| Model availability | PASS | PASS |
| Interactive application startup | PASS | PASS |
| LLM inference | PASS | FAIL (HTTP 500) |
| End-to-end natural-language SQL | PASS (3/3 examples) | Not reached |

The Linux launcher reached `Ollama and model ready`, connected using the existing SSH session, and displayed the question prompt. The first question failed with HTTP 500. A standalone `ollama run nemotron-3-nano:4b "Hello"` did not complete before it was manually interrupted. The underlying cause was not established; container memory or backend limitations are possible but unconfirmed.

**Conclusion:** Linux bootstrap provisioning passed after satisfying the documented host-key prerequisite and resolving the installer dependency issue. Full Linux inference and end-to-end compatibility did not pass. Native macOS remains the verified execution environment. Fresh remote deployment into an empty iLab directory, successful SQL error recovery, unseen-question accuracy and the extra-credit frontend remain outstanding. No source code or dependency changes were made for this milestone.
