# Mortgage Explorer acceptance report

## Test environment and scope

Acceptance was performed on December 4, 2026, on native macOS with Python 3.13.1, Streamlit 1.52.2, pandas 2.3.3, Paramiko 4.0.0 and sqlparse 0.6.1. Local inference used Ollama 0.40.11 and `nemotron-3-nano:4b` at temperature 0. Real database queries used Rutgers iLab1 and the populated 2017 New Jersey mortgage application database. The isolated remote environment at `~/cs336/project3/.venv` used psycopg2-binary 2.9.13 and sqlparse 0.6.1. Counts are observations of that database at test time.

## System architecture

The Streamlit session owns the selected data source, its SSH client and the last successful response. Mock Mode reads local fixtures. Live Mode calls the existing backend, which asks local Ollama for SQL, validates the statement and sends it over SSH stdin. A remote Python process opens a read-only PostgreSQL transaction. The backend packages the question, final successful SQL, full result and English answer as one response. A summary call receives up to 50 rows and the original row count. Display formatting operates on a copy.

## Offline regression tests

Run `python -m unittest discover -s tests -v` from the root after installing the combined requirements. At the integration baseline, all **18 tests passed**. The December 7 verification below covers the current 34-test suite. These tests substitute network and inference boundaries.

| Suite | Tests | Coverage |
| --- | ---: | --- |
| Backend integration | 13 | CLI, four-field response, retry, truncation, remote driver settings, rejected statements, host verification, timeout categorization, connection isolation/reuse/expiry and UI mode transitions |
| Numeric display | 2 | Numeric strings, currency, sorting, original values, mixed or high-precision inputs |
| Suggested questions | 1 | Clear a previous error and retain the last successful response |
| Prompt quality | 2 | Population and category guidance passed to generation; summary inputs at 0, 1, 50, 51 and 78 rows and required disclosure text |

The prompt tests inspect instructions and data passed to inference. Actual model behavior is evaluated separately below.

## Review findings and resolution history

| ID | Original finding | Change | Verification |
| --- | --- | --- | --- |
| P1 | The original client returned answer text only. The mock-only service could not supply live SQL and rows to the UI. | The backend returns question, final SQL, full result and answer together. The Live provider calls that backend. | CLI regression, protocol-level response test and successful questions outside the suggested list on iLab. |
| P2 | PostgreSQL numeric strings could sort lexically. | Convert recognized measures to numeric display types when safely representable. Preserve identifiers, original JSON and CSV. | Numeric display regressions; browser acceptance with 9.90 and 100.50. Unknown aliases and high-precision values can still remain text. |
| P3 | Selecting a suggested question left the previous submission error visible. | Clear the error when filling the draft and retain the successful response. | Streamlit regression covers suggestion selection after invalid input. |
| P4 | A valid query silently added a fictitious Mortgage loan-type filter and returned zero. | Ground dataset scope, categories and predicates in the question and schema. | Three equivalent questions, three live runs each; all nine agreed with the reference count. |
| P5 | The first truncated summary claimed the full list was unavailable. A later prompt still omitted the destination for full results. | Distinguish result count, sample and aggregate cells. Require a sample disclosure and table/CSV directions, and specify monetary precision. | Full-result UI checks, then final real-model summary retests on saved live results, including three truncated summaries. |

## Live end-to-end testing before P4/P5

The actual dashboard, SSH transport, PostgreSQL runner and Ollama model were used. The first connected attempt failed because the expected remote project directory and runner were missing. A separate read-only PostgreSQL check succeeded. After deployment, nine dashboard submissions completed. The following table includes the initial wrong answer and recovered failures. Reference values from the later independent SQL batch are identified separately from consistency checks.

| Question | Actual generated SQL (successful execution) | Reference or independent check | Actual result | Status |
| --- | --- | --- | --- | --- |
| How many mortgage applications are in the dataset? Return the total count. | `SELECT COUNT(*) FROM application JOIN loan_type_codebook lt ON application.loan_type = lt.loan_type WHERE lt.loan_type_name = 'Mortgage';` | 349563 | 0 | Fail (semantic) |
| Count every row in the application table, with no joins and no filters. | `SELECT COUNT(*) FROM application;` | 349563 | 349563 | Pass |
| Count applications by action_taken code, ordered by code. | `SELECT action_taken_codebook.action_taken, COUNT(DISTINCT application.application_id) AS cnt FROM application JOIN action_taken_codebook ON application.action_taken = action_taken_codebook.action_taken GROUP BY action_taken_codebook.action_taken ORDER BY action_taken_codebook.action_taken;` | Sum = 349563; individual groups had no separate reference run | 1→169196, 2→9586, 3→49214, 4→48680, 5→17940, 6→54938, 7→5, 8→4 | Pass after retry (group total checked) |
| Join application to loan_type_codebook and report the number of applications for each loan type name. | `SELECT lt.loan_type_name, COUNT(DISTINCT a.application_id) AS application_count FROM application a JOIN loan_type_codebook lt ON a.loan_type = lt.loan_type GROUP BY lt.loan_type_name;` | Conventional 250133, FHA-insured 81517, FSA/RHS-guaranteed 2068, VA-guaranteed 15845 | Conventional 250133, FHA-insured 81517, FSA/RHS-guaranteed 2068, VA-guaranteed 15845 | Pass after retry |
| What is the average loan amount in dollars for all applications? Round to two decimal places. | `SELECT ROUND(AVG(loan_amount_000s * 1000), 2) AS average_loan_amount_dollars FROM application;` | 299926.59 USD at cent precision | 299926.59 USD | Pass |
| Return exactly 55 distinct application IDs, lowest first, with no other columns. | `SELECT DISTINCT application_id FROM application ORDER BY application_id LIMIT 55;` | IDs 1–55 | 55 IDs; summary claimed full list unavailable | SQL pass / summary fail |
| List application IDs with application_id IS NULL. | `SELECT application_id FROM application WHERE application_id IS NULL;` | Primary key disallows NULL | 0 rows | Pass |
| Test SQL error recovery with a read-only count. On the first attempt count application_smoke_missing_column in application. If PostgreSQL reports that the column does not exist, correct the query to count all rows in application using COUNT(*). | `SELECT COUNT(*) FROM application;` | 349563 | 349563 | Count pass; no retry triggered |
| Return exactly 55 distinct application IDs, lowest first, with no other columns. | `SELECT DISTINCT application_id FROM application ORDER BY application_id LIMIT 55;` | IDs 1–55 | 55 IDs; summary mentioned only a sample | SQL pass / summary incomplete |

PostgreSQL rejected the first grouping query with ambiguous column SQLSTATE `42702` and the first loan-type join with grouping error `42803`. A fresh model generation corrected each statement. The dedicated request to provoke an error produced valid SQL immediately. Across nine submissions the trace counted 11 SQL generations, 11 database executions and nine summaries.

## SQL correctness after P4 and first P5 revision

The live test called the application’s Live service with a real SSH connection. Five hand-written reference queries ran independently of model generation on the same database. The three count phrasings ran in interleaved order three times each. Comparison ignores row order for the unordered category breakdown and checks order for the ID listing.

| Question | Runs | Actual generated SQL | Independent reference result | Actual result | Status |
| --- | ---: | --- | --- | --- | --- |
| How many mortgage applications are there? | 3 | `SELECT COUNT(*) FROM application;` | 349563 | 349563 | Pass |
| What is the total number of applications? | 3 | `SELECT COUNT(*) FROM application;` | 349563 | 349563 | Pass |
| Count all applications in the dataset. | 3 | `SELECT COUNT(*) FROM application;` | 349563 | 349563 | Pass |
| How many applications are for conventional loans? | 1 | `SELECT COUNT(*) FROM application WHERE loan_type IN (SELECT loan_type FROM loan_type_codebook WHERE loan_type_name = 'Conventional');` | 250133 | 250133 | Pass |
| How many applications are there for each loan type? | 1 | `SELECT lt.loan_type_name, COUNT(*) AS applications FROM application JOIN loan_type_codebook lt ON application.loan_type = lt.loan_type GROUP BY lt.loan_type_name;` | Conventional 250133, FHA-insured 81517, FSA/RHS-guaranteed 2068, VA-guaranteed 15845 | Conventional 250133, FHA-insured 81517, FSA/RHS-guaranteed 2068, VA-guaranteed 15845 | Pass |
| Show the 55 applications with the smallest application IDs. | 1 | `SELECT application_id FROM application ORDER BY application_id ASC LIMIT 55;` | 55 IDs in order, 1–55 | 55 IDs in order, 1–55 | IDs pass; summary omitted table/CSV |
| What is the average loan amount? | 1 | `SELECT AVG(loan_amount_000s) * 1000 AS average_loan_amount_usd FROM application;` | 299926.5903282399709000 USD | 299926.5903282399709000 USD | Pass |

For the 55-application request the model selected the IDs only. The comparison checks the ID projection of the reference rows; it does not establish that complete application records were displayed.

### Independent reference statements

- `SELECT count(*) AS n FROM application`
- `SELECT count(*) FROM application a WHERE EXISTS (SELECT 1 FROM loan_type_codebook c WHERE c.loan_type=a.loan_type AND lower(c.loan_type_name)='conventional')`
- `SELECT c.loan_type_name,count(*) FROM application a JOIN loan_type_codebook c USING (loan_type) GROUP BY c.loan_type_name ORDER BY c.loan_type_name`
- `SELECT * FROM application ORDER BY application_id ASC LIMIT 55`
- `SELECT avg(loan_amount_000s::numeric)*1000 AS dollars FROM application`

## LLM summary accuracy after the final P5 revision

These 15 Ollama calls reused the 13 live result payloads. SQL and PostgreSQL were not run again. The full row count was preserved and only the first 50 rows were supplied. Each original input was replayed once; the 55-row input was replayed twice more.

| Input | Retests | Observed answer or checks | Status |
| --- | ---: | --- | --- |
| Dataset total, three phrasings | 9 | Each answer reported 349,563. | Pass |
| Named and grouped loan types | 2 | The single count and all four label/count pairs agreed with the database. | Pass |
| Smallest application IDs | 3 | Every answer identified a sample, 50 supplied rows, 55 returned rows, the interactive table and CSV. | Pass |
| Average loan amount | 1 | The answer reported $299,926.59, rounded once to cents. | Pass |

Example final truncated answer: “This answer is based on a sample. The total row count is 55 and the sample includes 50 rows (IDs 1 through 50). View the full results in the interactive table or download the CSV.”

## Interactive table, CSV and debugging view

The Live table displayed all 55 IDs. Ascending sort began at 1 and descending sort at 55. The downloaded CSV header and every row matched the original response in query order. Debugging view exposed the submitted question, final successful SQL, raw database result and answer. Sorting, downloading and toggling debugging added no SQL executions or inference calls. Switching to Mock cleared Live output; switching back cleared Mock output.

## SSH connection management and database security

The exact iLab hostname initially lacked a trusted entry. The presented host key was matched to a previously trusted Rutgers alias before enrollment. Unknown host keys fail closed. Live login, disconnect, disabled submission while disconnected and subsequent authentication were observed. Consecutive live submissions reused a single session connection. The 15-minute idle timer, session isolation and cleanup during in-flight work were exercised offline. The form masks and clears the password; the client clears the Paramiko authentication-handler password after login.

Through the deployed runner, `SELECT 1` returned 1. A separate query returned `on` for `transaction_read_only` and true for SELECT privilege on application. A locking read matching no rows was rejected with SQLSTATE `25006`. These checks establish enforcement for the tested transaction, not a complete audit of role grants or server functions.

## Final review and known limitations

- Both providers expose the same four application fields. Full results can consume substantial memory in the remote runner, transfer, pandas and CSV export. Numeric conversion uses recognized measure names; other aliases may retain lexical sorting. Duplicate labels are disambiguated only for display.
- SQL validation checks tokens and statement type. Database transaction settings and least-privilege grants remain essential. Retry handles rejected SQL but cannot detect a valid query with the wrong meaning. Summary wording and selected detail columns vary with the model.
- At the integration baseline the bootstrap could replace the requirements file. The unified launcher checks both files before deployment. Inspect both before provisioning a shared directory. CLI debug mode prints model output and full results. The standard dashboard supplies sanitized error categories.
- A closed browser tab may leave its SSH session alive until the idle timer fires. Timeouts apply per operation and can accumulate across retries. The summary prompt refers to the dashboard table and CSV even when invoked through the text CLI.
- Both locally hosted fonts include SIL Open Font License 1.1 texts. Ignore rules cover project virtual environments, Python caches, dotenv files, Streamlit secrets, .pgpass, .ssh and *.log. Raw query artifacts and JSONL diagnostics belong outside the repository; these extensions are not universally ignored.
- Historical backend notes report unsuccessful inference in a Linux container. Native macOS was used for this acceptance. No general SQL accuracy rate or latency guarantee follows from this sample.

## Unified launcher verification

All 26 automated tests (18 original regression tests and eight launcher tests) passed on macOS. Live acceptance reused the installed Ollama model. A fresh model download, an empty-machine Ollama installation and Linux/WSL launcher operation were not tested end to end. The launcher tests cover menu/flags/help/exit, delegation to the legacy CLI, loopback binding and interrupt cleanup, mismatched remote files, reuse of the authenticated client across setup and queries, failed setup cleanup, and ownership of existing versus launcher-started Ollama processes.

A fresh project copy with no virtual environment installed the mock requirements and served the Streamlit health endpoint on loopback. Ctrl+C stopped that run. A second launch in the same directory reported that installed dependencies were reused and opened the dashboard again. Model download failure and SSH failure paths were exercised offline.

The Live acceptance copy used a separate project directory on iLab. On December 6, one browser login reached Connected after the remote setup and SELECT 1 check. In that same browser session, the dataset total was 349,563 and the conventional-loan count was 250,133. Both matched the prior independent references. No second password was requested between questions. Disconnect returned the browser to the login form. A second launcher process reused the local dependencies and prepared model.

On the second independent Live launch, one browser login reached Connected. The remote log showed dependency validation, module imports and SELECT 1 only. It showed no file publication, virtual environment creation or package installation. A real follow-up query returned 349,563 applications. The SSH session was explicitly disconnected. Ctrl+C initially delivered two stop signals to Streamlit and produced a shutdown traceback. The launcher now starts Streamlit in its own process session. A repeat Ctrl+C test exited with status 130, one stop message, and the existing Ollama service still responding.

## County scope and COUNT grounding · December 7, 2026

Two final Live batches on iLab PostgreSQL and local Ollama completed 26 calls across nine questions. Each call's executed SQL, returned values and final answer were compared with independent read-only references. The two original questions each ran six times. These results cover the tested dataset and question phrasings.

| Question | Calls | Reference and observed final result | Outcome |
| --- | ---: | --- | --- |
| How many distinct counties are in the database? | 6 | 21 rows in county | Pass |
| How many different counties are represented in the mortgage dataset? | 2 | 21 distinct county keys matched to applications | Pass |
| List all distinct counties in the database. | 2 | All 21 county names matched as a set | Pass |
| How many rows are in the application table? | 2 | 349,563 | Pass |
| how many row of data in this database? | 6 | 349,563 in the count cell and final answer | Pass |
| How many mortgage applications are there? | 2 | 349,563 | Pass |
| How many applications are there for each county? | 2 | All 21 county counts matched by composite key, plus 676 unknown | Pass |
| How many applications are there for each loan type? | 2 | Conventional 250,133 / FHA-insured 81,517 / FSA/RHS-guaranteed 2,068 / VA-guaranteed 15,845 | Pass |
| What is the average loan amount? | 2 | $299,926.59 at cent precision | Pass |

### What failed and how it was verified

**County counts.** The model generated `COUNT(DISTINCT state_code, county_code)`. Replaying this statement against PostgreSQL returned SQLSTATE `42883`, “function count(integer, integer) does not exist”. A separate baseline generation succeeded with a single-column count on this dataset. The original interactive request's retries were unavailable. The first repair normalized the syntax for simple composite keys, but four intermediate calls still counted a missing county among the location records and returned 22. One grouped answer described 22 counties even though the last group represented unknown geography.

The final revision recognizes narrowly phrased entity questions against declared table names and checks the generated sources during retry. Inventory uses the dimension table. Represented counties require a match through application and location on both county key columns. For example, the inventory query executed was `SELECT COUNT(*) FROM county`. The independent coverage reference counted the rows from `SELECT DISTINCT c.state_code, c.county_code FROM application a JOIN location l USING (location_id) JOIN county c USING (state_code, county_code)`. For the per-county breakdown, a left join retained unmatched applications, and the live county-code mapping reconciled the displayed keys to names. Both the table and the revised answer preserved the unknown group.

**COUNT summary.** The baseline executed `SELECT COUNT(*) FROM application` correctly, then replied “There is 1 row of data in this database.” The runner's row count described the one aggregate result row. The value in its only cell was 349,563. For recognized scalar COUNT shapes returning one nonnegative integer cell, deterministic answer generation now uses that cell directly. The final answer was “The application table contains 349,563 rows.” Simple grouped counts of up to 50 rows with missing keys also use their cells directly. Other query shapes keep the existing summary path and sample limit.

**Debugging view.** Success opens the current question, SQL, raw result and answer by default. Failure details open independently and list attempts in order. SQL excerpts are redacted for display, and server errors use sanitized categories and SQLSTATE when available. The prior success remains separately labeled. A local browser reproduction supplied three controlled wrong-source SQL candidates to the real validator after a successful Mock question. All three were rejected before execution. The screenshot shows that reproduction. The two final Live batches ran concurrently, so shared instrumentation could not reliably assign every intermediate candidate to an individual call. The comparisons above use each call's returned response.

![Failed query showing three rejected attempts and the last successful query](screenshots/failed-query-debugging.jpg)

**Offline verification.** All 34 tests passed (26 existing and eight in `test_query_grounding.py`). The new suite covers scalar COUNT grounding and recognition boundaries, inventory scope retry, composite DISTINCT syntax, grouped counts with missing keys, ordered and sanitized attempt history, summary failures after SQL success, and independent failure details alongside a retained success. Toggling the failure view added no query calls. These tests run without iLab credentials.
