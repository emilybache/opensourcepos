# Plan: a first TextTest test for OSPOS

This plan adds an approval-test suite using [TextTest](https://texttest.org) next to the existing
PHPUnit tests. It follows the TextTest agentic skills, mainly `texttest-webgui`, plus
`texttest-database` (MySQL/MariaDB), `texttest-commandline` and `texttest-design`.

## Goal

Add one "hello world" test, `LoginPage`. It starts OSPOS against its own fresh database, opens
`/login` in headless Edge, prints the page as text with html2ascii, and approves that printout.

## Decisions

| Topic | Decision |
|---|---|
| Branch | Work on the existing `texttest_demo` branch, not a new worktree |
| Browser | Microsoft Edge, headless, fixed window size 1920x1080 (Chrome is not installed) |
| Database server | The local MariaDB on port **3306**. `.env` says 3307, so the rig sets the port through an environment variable and `.env` is left unchanged |
| Database user | A **dedicated local test user** (proposed name `texttest`) that may create and drop databases. The rig reads its password from the `TEXTTEST_MYSQL_PASSWORD` environment variable; the password never goes in the test files |
| TextTest app name | `ospos` |
| Suite location | `texttest/` at the repository root |

## Current state of the machine

| | Status |
|---|---|
| TextTest and CaptureMock | Installed (`C:\TextTest\texttestc.exe`, `~/.texttest/config`) |
| PHP 8.4 (intl, mysqli, gd) | OK; `php spark serve` runs the app without a web server |
| MariaDB 13.1 | Running on port 3306 |
| MySQL ODBC driver | Installed (needed later, for dbtext) |
| Python 3.14 | OK; selenium, uitext, dbtext and pyodbc are not installed yet |
| Edge | Installed |
| Front-end assets | Built (gulp's asset tags are already in the views on this branch) |
| Database schema | Created by `php spark migrate` (no single SQL file) |

## Prerequisite (done by you, once)

Create the test user in MariaDB as root, choosing your own password:

```sql
CREATE USER 'texttest'@'localhost' IDENTIFIED BY '<password>';
GRANT ALL PRIVILEGES ON `osposdb\_%`.* TO 'texttest'@'localhost';
FLUSH PRIVILEGES;
```

Then set `TEXTTEST_MYSQL_PASSWORD` in your user environment. The grant covers only databases named
`osposdb_...`, so the test user can't touch the dev `ospos` database or the PHPUnit test database.

## Steps

### 1. Tools

- Create `texttest/venv` with Python 3.14.
- Add `texttest/requirements.txt` listing `selenium` and `uitext` (uitext provides `html2ascii`),
  and install them into the venv.
- Keep the venv out of git (add it to `.gitignore`).

### 2. Suite layout

```
texttest/
  config.ospos          executable: fixture.py; interpreter: the venv's python;
                        [collate_file] *_page:*_page.html
                        [collate_script] *_page: html2ascii from the venv
                        [run_dependent_text] filters for anything that changes per run
  testsuite.ospos       LoginPage
  fixture.py            the program TextTest runs (the "rig")
  step_definitions.py   setup(), close(), print_html_page(), and user actions later
  requirements.txt
  LoginPage/            no use_case.py yet, so the test just opens the page and prints it
    start_page.ospos    approved printout of the login page
    stdout.ospos, stderr.ospos
```

### 3. What the rig (`fixture.py`) does each run

1. Creates a private database `osposdb_<pid>` on `localhost:3306` as the `texttest` user.
2. Runs `php spark migrate --all` from the repository root against that database, with CodeIgniter
   settings overridden by environment variables (`database.default.hostname`, `.port`,
   `.database`, `.username`, `.password`; `CI_ENVIRONMENT`).
3. Starts `php spark serve` on a free port with the same environment, and waits until it answers.
4. Starts headless Edge at 1920x1080 and opens `http://localhost:<port>/login`.
5. Saves `start_page.html`. TextTest collates it through html2ascii into `start_page.ospos`.
6. In a `finally` block: saves `end_page.html` when a use case ran, quits the browser, stops the
   server, and drops the database, so the server doesn't fill up with test databases.

Each test has its own database and port, so tests can run in parallel later and never touch the dev
`ospos` database.

### 4. Run, read, approve

- Run without the GUI: `texttestc -d texttest -a ospos -con`.
- The first run fails with "new results". Read the printout against the saved HTML, and check
  `framework_tmp/*.collate_errs` in the kept sandbox: html2ascii can stop part-way through a page
  without failing.
- Add `[run_dependent_text]` filters for anything that changes between runs (CSRF tokens, ports,
  asset hashes, version strings, dates).
- Approve once the test passes twice in a row.

### 5. Next steps (separate changes)

1. A `LoginAsAdmin` test: a `use_case.py` that types the username and password, submits, and prints
   the home page.
2. dbtext (`MySQL_DBText`, subclassed to add the password) with JSON starting data, so tests can
   check which rows were created, updated or deleted.
3. A section in the docs on installing the tools and running the suite.

## Risks

- **html2ascii limits:** it doesn't print typed values, ticked boxes, chosen dropdown options or
  charts, and it can stop early with only a note in `collate_errs`.
- **Slow migrations:** running 49 migrations for every test may be slow. If so, migrate once into a
  template database and copy it for each test.
- **Session and config writes:** logging in may write sessions or settings. That matters once dbtext
  is added, and may need filtering.
