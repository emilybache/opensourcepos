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
| OSPOS environment | **`production`**, set by the rig without changing `.env`. `testing` was tried and rejected: CodeIgniter's testing mode is built for PHPUnit, so `spark` crashes without PHPUnit's bootstrap, sessions are never really started (a login wouldn't last to the next request) and logs go to an in-memory test logger. `development` would add the debug toolbar and unminified scripts to every printout. What testing mode offers (pre-filled login, no CSRF) isn't needed: use cases type the login details, and Selenium submits the real form with its CSRF token. See step 3 |

## Current state of the machine

| | Status |
|---|---|
| TextTest and CaptureMock | Installed (`C:\TextTest\texttestc.exe`, `~/.texttest/config`) |
| PHP 8.4 (intl, mysqli, gd) | OK; `php spark serve` runs the app without a web server |
| MariaDB 13.1 | Running on port 3306. Command-line client: `C:\Program Files\MariaDB 13.1\bin\mariadb.exe` (not on `PATH`; the rig no longer needs it) |
| MySQL ODBC driver | `MySQL ODBC 26.10 Unicode Driver`, used by dbtext |
| Python 3.14 | 3.14.3 at `C:\Python314`. selenium 4.55.0, uitext 1.4.0, dbtext 2.3.1 and pyodbc 5.5.0 installed in `texttest/venv` |
| uv | Installed. habit-hooks, ruff and deptry are installed as uv tools (see step 1b) |
| Edge | Version 158. Runs headless at 1920x1080 under Selenium; Selenium Manager downloads the matching msedgedriver itself, so no separate driver install |
| Front-end assets | Built (gulp's asset tags are already in the views on this branch) |
| Database schema | Created by `php spark migrate` (no single SQL file) |

## Prerequisite (done by you, once) — done

Create the test user in MariaDB as root, choosing your own password:

```sql
CREATE USER 'texttest'@'localhost' IDENTIFIED BY '<password>';
GRANT ALL PRIVILEGES ON `osposdb\_%`.* TO 'texttest'@'localhost';
FLUSH PRIVILEGES;
```

Then set `TEXTTEST_MYSQL_PASSWORD` in your user environment. The grant covers only databases named
`osposdb_...`, so the test user can't touch the dev `ospos` database or the PHPUnit test database.

Checked:

- `TEXTTEST_MYSQL_PASSWORD` is set in the Windows **user** environment. Processes started before it
  was set (such as an already-running Claude Code session or terminal) don't see it: restart them,
  or read it with `[Environment]::GetEnvironmentVariable('TEXTTEST_MYSQL_PASSWORD','User')`.
- `texttest@localhost` can log in on `127.0.0.1:3306`, and can create and drop an `osposdb_...`
  database. Its only grant of its own is `ALL PRIVILEGES ON osposdb\_%`.
- MariaDB also gives every user (`PUBLIC`) rights on `test` and `test\_%` by default. That is
  harmless here.

## Steps

### 1. Tools — done

- Created `texttest/venv` with Python 3.14.3.
- Added `texttest/requirements.txt` listing `selenium`, `uitext` (which provides `html2ascii`),
  `dbtext` and `pyodbc` (the last two came with step 5.2), and installed them into the venv.
- Added `texttest/venv/` to `.gitignore`.
- Checked: `texttest/venv/Scripts/html2ascii.exe` turns a sample page into text, and Selenium starts
  headless Edge at 1920x1080 and loads a page. On Windows the venv's programs are in
  `texttest/venv/Scripts/`, so `config.ospos` must point there (`python.exe`, `html2ascii.exe`).

### 1b. Code quality: habit-hooks — done

[habit-hooks](https://habit-hooks.com/) runs linters over the code and explains each problem it
finds. It checks the rig's Python code only, for now.

- Installed for all projects with uv, not in the rig's venv: `uv tool install "habit-hooks[python]"`
  (1.5.0), `uv tool install ruff` (0.17.7) and `uv tool install deptry` (0.25.1).
- `.habit-hooks/config.toml` at the repo root enables only the `python` plugin, with
  `files = ["texttest/**/*.py", "!texttest/venv/"]`. Setting `files` replaces the plugin's own
  exclusions, so the venv must be excluded by hand.
- **deptry is switched off** (`[sensors.deptry] disabled = true`). It looks for `pyproject.toml` or
  `requirements.txt` at the repo root and fails without them, and habit-hooks hides that failure. It
  would also call `uitext` unused, because the rig runs `html2ascii` rather than importing it.
- The `generic` plugin is not enabled: it needs `jscpd` added to OSPOS's `package.json`.
- Run it by hand with `habit-hooks --all` from the repo root. Exit 0 means clean, 1 means a finding
  that must be fixed, 2 means the tool itself failed. Each run prints a harmless hint to install the
  PHP plugin.
- **Claude Code Stop hook:** `.claude/settings.json` runs `.habit-hooks/claude_stop_hook.py`
  whenever Claude finishes a reply. On findings it sends them back to Claude to fix, once per turn;
  if they are still there, the reply ends and the user sees them instead, so the hook can't loop
  forever. The script sets `PYTHONUTF8=1` because habit-hooks writes in the Windows code page when
  its output is captured. `/.claude` is in `.gitignore`, so the hook setting stays on this machine;
  the script itself can be committed.
- **Extending it to the PHP code later:**
  1. `uv tool install "habit-hooks[python,php]"`. Name every plugin in one command, because each
     `uv tool install` replaces the last.
  2. Add `"php"` to `plugins` and widen `files`.
  3. Run `habit-sensors --all | habit-snooze --snooze` and commit `.habit-hooks/snooze.json`, so
     existing problems are recorded and only new or edited code is flagged.

### 2. Suite layout — done

```
texttest/
  config.ospos          executable: test_rig.py; interpreter: the venv's python;
                        [collate_file] *_page:*_page.html
                        [collate_script] *_page: html2ascii from the venv, with --ignore d-none
                        [run_dependent_text] empty so far: filters for anything that changes per run
  testsuite.ospos       smoke, shop
  test_rig.py           the program TextTest runs (the "rig")
  db_snapshot.py        saves and caches the migrated database (see "Slow migrations" under Risks)
  step_definitions.py   setup(), close(), print_page(), and the user actions use cases call
  php/rig.ini           loaded only by the rig's PHP processes; sets auto_prepend_file
  php/rig_env.php       puts the rig's settings in $_ENV before OSPOS reads .env
  requirements.txt
  smoke/LoginPage/      the use case only saves the page the rig opened: print_page("login")
    login_page.ospos    approved printout of the login page
  smoke/LoginAsAdmin/   see step 5.1
  shop/                 the sales tests and their starting data; see step 5.2
```

html2ascii reads no CSS, so it would print Bootstrap elements hidden with `d-none`, such as the
login page's migration messages. `--ignore d-none` leaves them out; the page's JavaScript toggles
that class, so they appear in the printout when they are visible on screen.

Text meant only for screen readers is printed, on purpose: it is part of what the page tells a
user. jQuery UI's autocomplete, for instance, announces "2 results are available" under its
suggestion list. It writes that a moment after the list appears, so `search_item()` waits for it
before the use case saves the page; without the wait, `FindItemByName` failed on some runs.

### 3. What the rig (`test_rig.py`) does each run — done

1. Creates a private database `osposdb_<pid>` on `127.0.0.1:3306` as the `texttest` user, with
   dbtext (through ODBC; see step 5.2).
2. Loads the migrated schema from a cached snapshot (see "Slow migrations" under Risks). Only when
   the migrations have changed does it build a new snapshot: it runs `php spark migrate --all` from
   the repository root against a separate `osposdb_build_<pid>` database, then checks that
   `ospos_migrations` exists: **spark migrate exits with 0 even when it can't connect.** Then loads
   the test's starting data and saves the start state (step 5.2).
3. Starts `php spark serve` on a free port, and waits until `/login` answers.
4. Starts headless Edge at 1920x1080 and opens `http://localhost:<port>/login`.
5. Saves no pages itself. Each use case saves the pages it wants compared, naming each one:
   `print_page("login")` writes `login_page.html`, which TextTest collates through html2ascii into
   `login_page.ospos`. The smoke tests save `login_page`; the shop tests save `register_page` and
   `receipt_page` and not the login page.
6. Runs the test's `use_case.py`. A use case starts with
   `from step_definitions import *` and calls steps by name, such as
   `scan_item("Coffee Beans 250g")`. The browser lives in `step_definitions` (a module variable
   that `setup()` sets), so no step takes it as an argument. Helpers that aren't user actions start
   with `_`, which keeps them out of `import *`.
   Use cases name items as the scenarios do. After loading the starting data, the rig reads each
   item's name and item number from `ospos_items`, and each item kit's name and
   `item_kit_number` from `ospos_item_kits`, and gives the map to `setup()`; `scan_item()` types
   the number, as a barcode scanner would. An unknown name fails the step, and so does a name
   shared by two items or kits.
7. In a `finally` block: quits the browser,
   stops the server (with `taskkill /T` on Windows, because spark serve runs `php -S` as a child
   process), writes the database changes (step 5.2) and drops the database. `server.log` stays in
   the sandbox for debugging.

Each test has its own database and port, so tests can run in parallel later and never touch the dev
`ospos` database. With the schema snapshot cached, the whole suite of 13 tests runs in about 55
seconds.

**How the rig configures OSPOS without touching `.env`.** Plain environment variables don't work:

- This PHP has `variables_order = "GPCS"`, so `$_ENV` holds only what CodeIgniter loads from `.env`,
  and CodeIgniter reads `$_ENV` first. So `.env` beats the process environment, even for
  `CI_ENVIRONMENT`.
- PHP on Windows drops environment variables whose names contain dots (`database.default.port`).
- A `database.default.DSN` doesn't help either: CodeIgniter passes a DSN's port to mysqli as a
  string, which mysqli rejects.

So the rig passes its settings as one JSON variable, `TEXTTEST_OSPOS_SETTINGS`. It also adds
`texttest/php/` to `PHP_INI_SCAN_DIR` (with a leading path separator, so PHP's own scan directory
is kept), and `rig.ini` there makes PHP run `rig_env.php` first in every process. That script copies
the settings into `$_ENV` and `$_SERVER`, and CodeIgniter's `.env` loader doesn't overwrite values
that are already set. The settings are `CI_ENVIRONMENT=production` (no debug toolbar, minified
assets, CSRF on, no pre-filled login), `app.allowedHostnames=localhost:<port>`,
`database.default.*`, and `cache.file.storePath`, set to `app_cache/` in the sandbox.

**Each test has its own OSPOS cache.** OSPOS's file cache (normally `writable/cache/`) holds two
things that must not be shared. The login page's rate limiter allows 5 login attempts a minute
per IP address and per username: with a shared cache, two suite runs in a row went over it, and
tests failed with "Too many attempts" in place of the home page. The cache also holds the Office ›
Configuration settings, which would leak between tests' databases and into the dev server once
a test changes a setting.

`testing` mode was tried and doesn't work for a served app: CodeIgniter expects PHPUnit's bootstrap
(`spark` crashes on an undefined `SUPPORTPATH`), never starts real sessions, so a login wouldn't
last to the next request, and sends log messages to an in-memory `TestLogger`. The things it would
have offered aren't needed: use cases type the login details, and Selenium submits the real form
with its CSRF token.

### 4. Run, read, approve — done

- Run without the GUI: `texttestc -d texttest -a ospos -con` (add `-keeptmp` to keep the sandbox
  in `~/.texttest/tmp/` for reading `server.log`, the saved HTML and `framework_tmp/*.collate_errs`).
  For each test whose results differ, `-con` asks "View details(v), Approve(a) or continue(any other
  key)?" and waits for an answer, so a run from a script with no input never ends: pipe in one
  answer per test, for example `printf 'n\n%.0s' {1..20} | texttestc ...`.
- `LoginPage` is approved: `login_page.ospos` (the printout below), with empty `output.ospos` and
  `errors.ospos`. html2ascii printed the whole page (no `collate_errs`).
- It passed three runs in a row after approval.
- **No `[run_dependent_text]` filters are needed yet.** What changes between runs (the CSRF
  token, the port, the database name, asset hashes in script tags) is in the HTML but not in
  the printout. The section is in `config.ospos`, empty, for when a page prints such values.

```
Open Source Point of Sale Logo

Welcome to OSPOS!
=================

=== _Username_ === Username
=== _Password_ === (password) Password
Button 'Go'
Open Source Point of Sale Logo Open Source Point of Sale
```

### 5. Next steps (separate changes)

1. A `LoginAsAdmin` test — done: approved (`login_page.ospos`, `home_page.ospos`, empty
   `output.ospos` and `errors.ospos`) and passing on repeat runs. Its `use_case.py` saves the login page,
   then runs `log_in("admin", "pointofsale")` (the administrator the migrations create).
   `log_in()` in `step_definitions.py` types into `#input-username` and `#input-password`, clicks
   `#submit-button`, and waits for the next page to load. The use case then saves the home page
   as `home_page.html`. Found along the way:
   - **Encoding:** html2ascii reads files in the platform's encoding (cp1252 on Windows), so `©`,
     `·` and `&nbsp;` came out as `Â©` and so on. `print_page()` now saves the HTML as ASCII
     with character references (`&#169;`), which prints correctly on any platform.
   - **Filters** in `[run_dependent_text]` for the home page: the header's live clock, the
     footer's copyright year (`date('Y')`), and the footer's version and commit.
2. dbtext with starting data — done, together with the first sales test,
   `shop/CashSaleWithChange` (see [texttest-scenarios.md](texttest-scenarios.md)). How it works:
   - **Where data lives.** Data that most tests in a suite use is defined once, in the suite's
     folder; data that only one test uses is defined in that test's folder, and nowhere else.
     The suite tree:
     ```
     texttest/
       smoke/                        login tests
         LoginPage/                  saves login_page
         LoginAsAdmin/               saves login_page, logs in, saves home_page
                                     (neither has starting data: migrations create all they need)
       shop/                         the suite for selling: register, payments, receipts
         ospos_items.table           rows most shop tests use (now: Coffee Beans 250g, Coffee
         ospos_item_quantities.table   Mug, Tea Towel)
         CashSaleWithChange/         no data of its own
         SeveralItemsPaidExactlyByDebitCard/
         ChangeQuantityOnTheRegister/
         SplitPaymentCashAndCreditCard/
         FindItemByName/
         SaleForNamedCustomer/
           ospos_people.table        Bella Baker: only this test has a customer so far
           ospos_customers.table
         PercentDiscountOnOneLine/   the discount tests (section 4 of the scenarios)
         DiscountOver100PercentIsRefused/
         FixedAmountDiscountOnOneLine/
         OverridePriceOnTheRegister/
         SellItemKit/
           ospos_item_kits.table     the Coffee Gift Set: only this test has a kit
           ospos_item_kit_items.table
     ```
     Only data the current tests use is defined. Add a row to `shop/` when a second test there
     needs it; until then it belongs to the one test that uses it.
   - **How the levels merge.** Each table is one file in dbtext's `.table` format (`ROW:` blocks of
     `column: value` lines; `None` for NULL), listed in `config.ospos` as
     `copy_test_path_merge:<table>.table`. For a *file*, TextTest appends each level's copy to the
     one above it (suite's rows first, then the test's), so a test adds rows to a table without
     repeating the suite's. JSON can't be used for this: two JSON lists appended aren't valid JSON.
     (`dbtext_database_path`, the skill's usual way, merges a *folder*, where a test's file
     replaces the suite's file of the same name instead of adding to it.) Every table that any test
     fills needs its own config line.
   - **Leaving data out.** A test can only add rows, not remove the suite's. A test that needs a
     row absent (an item that isn't in the catalogue) should use a different key, or go in a
     suite of its own.
   - **The rig, now:** creates the database with dbtext, migrates it, loads the `*.table` files
     TextTest copied into the sandbox, then writes
     the whole database to `db_start/` in the sandbox. After the use case, and after the server has
     stopped, `dumpchanges` compares the database with `db_start/` and writes `db_created.ospos`,
     `db_updated.ospos` and `db_deleted.ospos`. Comparing with the state after migration, not with
     the starting data, is what keeps the hundreds of rows the migrations create out of the
     results.
     `ospos_sessions` is left out: every page view writes to it. The login tests write no
     database results at all.
   - **`OsposDBText`** subclasses `MySQL_DBText` in three ways: it connects as the `texttest`
     user on port 3306 with the password from the environment, and with no database named, so no
     `master` database is needed; it turns foreign key checks off while loading, because the
     MySQL ODBC driver reports a foreign key failure as a general error, so dbtext's
     load-it-again-later retry never runs; and it turns `Decimal` values into strings, or every
     row with a price compares unequal to its start state and shows up as updated.
   - **Timestamps** such as `sale_time` don't appear in the results: dbtext leaves out
     `timestamp` columns that have a default. So no filters for them are needed.
   - **Checkpoints.** A use case saves each page it wants compared with `print_page("<name>")`;
     `CashSaleWithChange` saves `register_page` just before completing and `receipt_page` after. The receipt's date and
     time are caught by the existing clock filter.
   - A run of the whole suite (13 tests, one after another) takes about 55 seconds, plus about 20
     seconds once after the migrations change (see "Slow migrations" below).
   - Not available: TextTest's "Database setup run" (`TEXTTEST_DB_SETUP`), for making new starting
     states from a run, comes with `dbtext_database_path`, which this suite doesn't use. A sales
     history for a test can be made by hand, or by running the sale with `-keeptmp` and copying
     the rows from `db_created.ospos` (which is JSON) into `.table` form.
3. A section in the docs on installing the tools and running the suite.

## Risks

- **html2ascii limits:** it doesn't print typed values, ticked boxes, chosen dropdown options or
  charts, and it can stop early with only a note in `collate_errs`.
- **Slow migrations (solved):** running the 49 migrations takes about 20 seconds. The rig runs them
  only when `app/Database/Migrations/`, `migration_helper.php` or `texttest/db_snapshot.py` changes,
  saves the result as `ospos_schema_<fingerprint>.sql` in TextTest's temporary folder (`TEXTTEST_TMP`, normally
  `~/.texttest/tmp`, shared by every checkout), and each test loads that file in under a second.
  Delete it to force a rebuild after changing models or libraries the migrations use. Snapshots
  unused for 14 days are deleted. Run outside TextTest, the rig uses `texttest/cache/` instead.
- **Edge driver download:** Selenium Manager fetches msedgedriver over the internet the first time
  and whenever Edge updates. It caches the driver, but a machine with no internet access will need
  a driver installed by hand.
- **Session and config writes (solved):** every page view writes to `ospos_sessions`, so the rig
  leaves that table out of the database results. No other table has needed filtering so far.
