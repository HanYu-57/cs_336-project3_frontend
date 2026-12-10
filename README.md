# Mortgage Explorer · CS336 Project 3

Ask a natural-language question about the 2017 New Jersey mortgage dataset. The forest-green Streamlit dashboard starts in **Mock Mode**. **Live Mode** uses your local Ollama server and a read-only PostgreSQL query runner on Rutgers iLab. The integrated backend lives in `backend/`; its original notes and historical test results are in [backend/readme.md](backend/readme.md).

## Team

| Member | Contributions |
| --- | --- |
| Jianxuan (Jamie) Xiao | Backend. iLab script, SSH tunnel, Ollama integration, SQL error retries, benchmarked 9 models and picked nemotron-3-nano:4b, automatic setup script |
| Hanyu Lu | Extra credit Streamlit frontend and the unified start.py launcher |
| Lucy Zeitler | Collected the AI transcripts and did the final check against the submission list |
| Pratham Bhatt | Added the Project 2 SQL scripts in sql/, tested and set up the program on Windows through WSL, fixed the summary prompt so amounts stored in thousands are reported in dollars, recorded the demo video, wrote these README sections |

## Demo video

https://drive.google.com/file/d/1i_uO_yaxdtFkP1pEgTGFAwHsKeQ3e807/view?usp=sharing

## Database setup

The program queries the PostgreSQL database that belongs to the NetID you log in with, so that database needs our tables first.

1. Download the HMDA 2017 New Jersey all records CSV (hmda_2017_nj_all-records_labels.csv) from the CFPB HMDA historic data page.
2. Put the CSV and the two files in sql/ in the same folder on iLab.
3. In psql, run `\i preliminary.sql` and then `\i normalize.sql`.

preliminary.sql creates the raw table and loads the CSV. normalize.sql builds the normalized tables the LLM queries.

## Running on Windows

The program is built for macOS and Linux. On Windows we ran it through WSL.

1. Open PowerShell as administrator and run `wsl --install`, then restart and create an Ubuntu user.
2. In Ubuntu, copy the project into the Linux home folder, because the virtual environment fails to build on the Windows drive: `cp -r /mnt/c/path/to/project ~/project3` then `cd ~/project3`.
3. Run `sudo apt update && sudo apt install -y python3-venv python3-pip zstd`.
4. Install Ollama with `curl -fsSL https://ollama.com/install.sh | sh`.
5. Older NVIDIA cards like the GTX 1660 Ti run very slowly on Ollama's CUDA 13 build. To force CUDA 12, run:
   `sudo mkdir -p /etc/systemd/system/ollama.service.d`
   `printf '[Service]\nEnvironment="OLLAMA_LLM_LIBRARY=cuda_v12"\n' | sudo tee /etc/systemd/system/ollama.service.d/override.conf`
   `sudo systemctl daemon-reload && sudo systemctl restart ollama`
6. Run `python3 start.py --cli`, or `python3 backend/start.py --debug` to see the SQL and database result for each question.

sudo asks for your Ubuntu password. The iLab prompt asks for your Rutgers NetID password.

## Did we do the extra credit?

Yes, all three parts.
1. Working frontend. A Streamlit dashboard with a question box, the LLM answer and the result table. You can ask a new question after each answer.
2. Interactive tables. Sortable result grid with CSV download.
3. Debugging view. A toggleable panel that shows the question, the SQL query, the database result and the LLM answer in separate boxes.

## What we found challenging

Getting a 4B model to write correct SQL for a schema with many tables. It would pick the wrong column or forget a join or a GROUP BY, so the program sends the database error back to the model and retries. Count queries were another issue because the model would sometimes say "1" since the result had one row, so count results are now formatted directly from the table. Money amounts were also tricky. The income columns are stored in thousands, and the model reported $159.58 instead of $159,578 until we added a units rule to the summary prompt. Setup on Windows took a while too, between WSL and Ollama running very slowly on an older GPU until we forced CUDA 12.

## What we found interesting

How much the prompt mattered. One extra sentence in the summary prompt fixed the units problem, and small changes to the SQL prompt changed whether the model wrote working queries. It was also interesting to watch the retry loop fix a broken query by itself. Comparing 9 models showed big differences in SQL quality even at the same size.

## Sources

Library documentation for Ollama, Paramiko, psycopg2, Streamlit and pandas. The SQL scripts cite the PostgreSQL docs they used. AI help is in the transcripts folder.

## AI transcripts

All AI chat transcripts are in the transcripts/ folder.

## Start here

From a fresh checkout on macOS or Linux with Python 3.10+ and venv support, run this command from the project root:

```bash
python3 start.py
```

| Menu | Direct command | First launch |
| --- | --- | --- |
| CLI | `python3 start.py --cli` | Runs the original terminal setup and question loop. Enter the iLab password once in the terminal. |
| Live Dashboard | `python3 start.py --live` | Prepares the dashboard environment and local Ollama model, opens Streamlit, then provisions iLab when you select **Connect** in the browser. |
| Mock Dashboard | `python3 start.py --mock` | Installs frontend dependencies and opens the local sample dataset. No iLab or Ollama setup is needed. |
| Exit | Menu option 4 | Exits immediately. Use `--help` to list the supported command-line options. |

Dashboard modes share the root `.venv`. Subsequent launches check the installed versions and reuse matching packages and model weights. Streamlit listens on loopback, prints its URL and opens the default browser. For Live Mode, verify the SSH host key beforehand as described below. Provisioning and analytical queries share the browser session’s authenticated SSH connection. Check setup progress in the terminal. If a remote runner or requirements file differs, compare it with the copy under `backend/` and resolve the difference before reconnecting.

Press Ctrl+C in the launcher terminal to stop the dashboard and any Ollama server process it started directly. An already-running Ollama server stays available. Installed packages, model weights and remote project files persist for the next launch.

## Manual dashboard startup

From the project root on macOS or Linux (including WSL), use Python 3.10+:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open the local URL printed by Streamlit. For a mock-only installation, install `requirements-frontend.txt` instead. Mock Mode needs neither an iLab account nor a running model. Suggested questions fill the editor; **Run query** submits it. To test an empty result, enter **Which denial reasons are listed on more than 1,000,000 applications?**

## Live prerequisites and first-time provisioning

These steps contact real services. The offline regression suite below does not need them.

1. Use an iLab account with access to the populated Project 2 database. Verify the fingerprint of `ilab1.cs.rutgers.edu` through a trusted Rutgers source before storing the host key in your local OpenSSH known_hosts file. The dashboard uses Paramiko's default reject policy for unknown or changed keys.
2. On the local machine, run Ollama with model `nemotron-3-nano:4b`. The backend bootstrap checks the local server at `http://127.0.0.1:11434`; the dashboard also honors `OLLAMA_HOST`. Use a local endpoint for local inference.
3. The dashboard expects `~/cs336/project3/ilab_script.py` and `~/cs336/project3/.venv/bin/python` on iLab. For a runner-only installation, inspect the destination first. Compare any existing runner and requirements file against `backend/ilab_script.py` and `backend/requirements.txt` (SHA-256 or byte comparison). Resolve differences before installing. Create missing directories under your home directory and copy only missing files. In the new remote project directory, run `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements.txt` and `.venv/bin/python -m pip check`. Inspect an existing virtual environment before reusing it. This uses a per-project environment and requires access to the Python package index on first installation.
4. From that directory, verify the deployed runner with `.venv/bin/python ilab_script.py --json 'SELECT 1'`; expect one row containing `1`. Check the application connection with `SELECT current_setting('transaction_read_only'), has_table_privilege(current_user, 'application', 'SELECT')`; expect `on` and `true`. A locking read with no matching rows (`SELECT application_id FROM application WHERE false FOR SHARE`) should be rejected with SQLSTATE `25006` in the read-only transaction. These probes leave the data unchanged.
5. Select **Live Mode**, enter your NetID and password in the local dashboard, then select **Connect**. Connected sessions show **Disconnect**. Direct Streamlit startup expects a provisioned runner. The unified Live launcher enables provisioning at browser login. For the original terminal interface, run `python backend/start.py` and enter `exit` to quit. A preconfigured CLI can also run `python backend/database_llm.py --user YOUR_NETID` with the combined dependencies installed.

## Connection ownership and errors

Each Streamlit session opens one SSH client in the Streamlit process. Reruns and successive queries reuse it. The terminal bootstrap and other browser sessions have their own connections. Password input is masked, cleared on submission and used only to authenticate; keep credentials outside project files. There is no shared connection cache.

Disconnecting or switching data sources closes the client and clears the previous result and error. After 15 minutes without a query, a background timer closes the client, including when a tab has disappeared. In-flight queries hold the connection until they finish. An open Live page checks connection status every 15 seconds; each submission also checks the transport. Reconnect explicitly after expiry or transport failure. SSH connect/auth/banner timeouts are 15/30/30 seconds, with a 30-second keepalive. The backend uses a 60-second SSH channel timeout, a 30-second database statement timeout and a 180-second Ollama request timeout. These per-operation limits do not cap the combined duration of retries.

The dashboard distinguishes SSH, database query and Ollama failures and displays a short message. In the current mode a failed query preserves the last successful result. Login, mode switches and presentation controls do not run an analytical query.

## Results and read-only execution

Both providers return `question`, `sql`, `result` and `answer`. The Live path calls the backend's `answer_question()` with the SQL and summary prompts and up to two retries after the first SQL attempt. After each successful submission, **Debugging view** opens automatically in both modes and shows the submitted question, executed SQL, original result and final answer. You can collapse it and reopen it without running SQL or inference. The table and **Download CSV** include every returned row. Only the summary prompt uses a sample of at most 50 rows and the truncation flag.

If a Live request fails with attempt details, **Failed query · Debugging view** opens separately. It shows the failed question and ordered attempts, including SQL when available and a sanitized error category or PostgreSQL SQLSTATE. A statement rejected locally never reached PostgreSQL. **Last successful query** identifies the earlier answer and table retained below the failure.

For a recognized scalar COUNT with a single integer result, the backend formats the returned cell directly. For example, counting the application table returned one result row whose value was **349,563**. Earlier model summaries sometimes reported the result-set size of one. Small, simple grouped counts with a missing key can also be rendered directly, labeling the missing key as **unknown**. Other queries use the summary model.

County inventory and county coverage have different scopes. The county table identifies each county by the pair `(state_code, county_code)`. Inventory counts its rows. Coverage follows `application → location → county` using both county key columns. PostgreSQL accepts a composite distinct count as `COUNT(DISTINCT (state_code, county_code))`. Counting pairs directly from location once yielded 22 because a missing county formed an extra group. Live verification found **21** counties in inventory and **21** represented by applications. A breakdown of all applications also retained **676** with unknown county.

Known measures use numeric display types when safe. Duplicate column names receive unique labels in the display frame only. CSV retains the original column names, values and query order, including after clicking a column header to sort.

The client and supplied remote runner check for a single SELECT, including read-only WITH queries, and reject modifying subqueries and SELECT INTO. The runner starts a read-only PostgreSQL transaction. Configure the database login with only the necessary read privileges and appropriate function permissions. SQL token inspection does not establish database grants. The acceptance report records the tested transaction settings and database privileges.

## Offline tests

```bash
python -m unittest discover -s tests -v
```

Install the combined local requirements first. The tests replace network and inference boundaries, exercise the real backend retry and summary path, and simulate the iLab driver's read-only settings. They do not need remote setup, model downloads, a real database or credentials.

## Features and system architecture

The dashboard keeps the submitted question, English answer, sortable result grid, CSV export and expandable debugging details together. Suggested questions populate the editor for review. The default Mock Mode runs entirely on local fixtures.

```text
Streamlit session → frontend/query_service.py
  Mock → local examples → response
  Live → session-owned SSH client + backend/database_llm.py
       → local Ollama generates SQL → local SELECT validation
       → SSH stdin → iLab runner → read-only PostgreSQL transaction
       → full rows → table, CSV and debug JSON
       → recognized counts → deterministic answer from result cells
       → other results → first 50 rows + total row count → local Ollama → English answer
```

The technology stack includes Python, Streamlit, pandas, Paramiko, sqlparse, Ollama and PostgreSQL. The iLab runner uses psycopg2. The browser loads the bundled Inter and JetBrains Mono fonts from this project. Both license files are under `static/fonts/`.

| Repository path | Purpose |
| --- | --- |
| `app.py`, `frontend/` | Session state, mode selection, connection management, display conversion and mock examples |
| `backend/` | Terminal client, bootstrap, SQL and summary prompts, remote runner and remote requirements |
| `requirements.txt`, `requirements-frontend.txt` | Combined local environment and smaller mock-only environment |
| `sql/` | Project 2 scripts that create and load the database |
| `.streamlit/`, `styles/`, `static/` | Theme, local assets and font licenses |
| `tests/`, `docs/` | Offline regression suite, acceptance report and browser screenshots |

## Prepare the local model

Install Ollama for your operating system. With the Ollama app running (or `ollama serve` in a separate terminal), run:

```bash
ollama pull nemotron-3-nano:4b
ollama list
ollama run nemotron-3-nano:4b "Reply with READY."
```

The pull downloads model weights to the local Ollama installation. Run the dashboard commands above from a fresh checkout or extracted project directory containing `app.py`. For Live Mode, the populated database and iLab access are external prerequisites. The remote runner defaults to the iLab account's database and database user; libpq handles authentication on iLab.

## CLI and setup behavior

For a provisioned iLab environment, activate the local virtual environment from the installation steps and run `python -m backend.database_llm`. Enter your NetID and password at the prompts, ask a question, and type `exit` to close the session. Use `python -m backend.database_llm --help` for host, remote path and model options.

The optional `python backend/start.py --setup-only` bootstrap creates its own local environment, runs remote setup and prepares Ollama. It verifies both remote files by content and stops on a mismatch. Inspect an existing deployment before using the bootstrap. For manual deployment follow the runner-only instructions above. Debug CLI output can include SQL and full results; keep it out of shared logs.

## Screenshots and verification

| Dashboard state | Actual application screenshot |
| --- | --- |
| Default data source | [Mock Mode](docs/screenshots/mock-mode.png) |
| Awaiting authentication | [Live Mode disconnected](docs/screenshots/live-disconnected.png) |
| Authenticated | [Live Mode connected](docs/screenshots/live-connected.png) |
| Successful database query | [Live query results](docs/screenshots/live-query-results.png) |
| Failed query, retry history and retained success (controlled browser test) | [Failed query Debugging view](docs/screenshots/failed-query-debugging.jpg) |
| SQL and original result inspection | [Debugging view](docs/screenshots/debugging-view.png) |

Run `python -m pip check` after installation. The [testing report](docs/testing-report.md) distinguishes the offline suite, actual iLab queries and summary-only retests. It records the failures that motivated the fixes.

## Known limitations

SQL can execute successfully while answering the wrong question. Prompt acceptance covers the listed questions and model configuration. Exact decimal text and unrecognized aliases can remain text in the table; their sort order can be lexical. A query's full rows are materialized on iLab and locally, so broad listings can consume substantial memory. Native macOS was the validated Live environment, and Windows was tested through WSL as described above. The backend notes record an unsuccessful Linux container inference run. The model sometimes adds stray spaces inside hyphenated labels, for example writing "Debt- to- income ratio".