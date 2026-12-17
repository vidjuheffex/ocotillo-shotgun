# Shotgun Demo

Requires **Ocotillo 0.14.8 or later** and the sibling **Ocotillo Reactive** checkout including the Qt package.

An **Ocotillo Scheme** walkthrough for the Shotgun query DSL and
Reactive Qt. The window opens maximized on **Basic Usage**. This demo follows
a Task query from Scheme to the results table and the selected task's detail card.
The **Async/Await** tab shows how a click counter stays responsive during a query.

## What to try

1. Pick **In progress (ip)** and switch between **Scheme** and **Python** to compare the same status filter.
2. Click **Run query**. The returned tasks populate the table on the right.
3. Click a task. The detail card looks up its ID in those same results and displays
   its project, shot or asset, assignees, and dates. Try **Final (fin)** and run
   again to see the selection clear when the previous task is filtered out.
4. In **Async/Await**, click **Run query** and then **Add one** a few times.
   Each click increases the counter immediately. The sample query takes two
   seconds, then the task count updates independently.

5. In **Writing Data**, choose **Final** for Matchmove. The saved status stays
   **In progress** until you click **Save status**. Switch languages to compare
   how each example uses the returned Task.

## Setup

Use Python **3.12–3.14** and [uv](https://docs.astral.sh/uv/). Keep
[Ocotillo Reactive](https://github.com/vidjuheffex/ocotillo-reactive) next to
`ocotillo-shotgun`. The demo needs a checkout that exports `async` and `await`
from `(reactive qt)`. These exports were added after Reactive 0.3.0.

```text
parent/
  ocotillo-shotgun/
    demo/                    # this directory
  ocotillo-reactive/
    qt/
```

Run the following commands from `ocotillo-shotgun/demo/`.

```sh
uv sync --locked
uv run --locked --no-env-file ocotillo main.scm --offline
```

The demo has its own `pyproject.toml`, `uv.lock` and `.venv`. It installs
Ocotillo Scheme from PyPI and uses editable local sources for the parent
Shotgun package and both Reactive packages. Changes to those checkouts are
visible in the demo. The library's own environment stays independent.

Qt needs a desktop session for normal use. On Linux you may also need the system
Qt/xcb/Wayland platform libraries; `QT_QPA_PLATFORM=offscreen` is for tests only.

## Connect to ShotGrid

Live reads use `demo/.env` when launched from this directory. Start with the
placeholder `.env.example`, then create your local `.env` (ignored by Git) and fill in the
site plus exactly one authentication mode. Never paste credentials into Scheme,
source control, screenshots, or error reports. Prefer a dedicated
least-privilege/read-only account or script.

The real `(ocotillo shotgun)` library accepts these environment **names**:

| Setting | Meaning |
| --- | --- |
| `SHOTGUN_URL` | Your site URL; always required |
| `SHOTGUN_SCRIPT_NAME` + `SHOTGUN_SCRIPT_API_KEY` | Script authentication |
| `SHOTGUN_LOGIN` + `SHOTGUN_PASSWORD` | User authentication |
| `SHOTGUN_AUTH_TOKEN` | Optional 2FA adjunct for login/password, not a standalone mode |
| `SHOTGUN_SESSION_TOKEN` | Session-token authentication |

Choose **exactly one complete authentication mode**. Incomplete or conflicting
modes are rejected. The constructor loads `.env` from the **current working
directory**, without overriding already-exported variables. `uv --no-env-file`
keeps uv from pre-loading dotenv values; Shotgun loads them lazily on the first
click of **Run query**. Run from this directory:

```sh
cp .env.example .env   # edit .env with your private credentials
uv run --no-env-file ocotillo main.scm --live
```

Reactive's live host supports the same UI in development mode. The `main.scm`
entry point dispatches to the live host when `--dev` is the first argument or
`SHOTGRID_PULSE_DEV=1`; otherwise it runs the regular application. Use these
commands from this directory:

```sh
uv run --no-env-file ocotillo main.scm --dev
uv run --no-env-file ocotillo main.scm --dev --offline
uv run --no-env-file ocotillo main.scm --dev --live
SHOTGRID_PULSE_DEV=1 uv run --no-env-file ocotillo main.scm --offline
```

The live control is a small floating **λ button at the bottom-right of the
demo window**, over the hosted content. It stays anchored as the window is
resized; click it for build diagnostics or **Restart with fresh state**. Saving
a watched source briefly animates its ring. Build failures and restart warnings
are also reported in the status bar. The dispatcher launches `app.scm` in dev
mode so the live host watches the UI source rather than recursively relaunching
`main.scm`; edit `app.scm` and its imported demo/library sources to rebuild the
panel while the host stays running. The old `dev.scm` entry point remains as a
compatibility alias to `main.scm`.

The app is offline by default. Pass `--offline` to select sample mode explicitly.
In live mode, **Basic Usage** and **Async/Await** each initialize their own
client on the first click of **Run query**. **Writing Data** always uses a
local sample. `--check` and `--smoke` always run offline.

Failures display a credential-safe message and retain the previous results. Check
the selected authentication settings, site access, and permissions for the
standard Task fields. Restart the app after changing credentials.

## Basic Usage

Switch between **Scheme** and **Python** above the code pane to compare
Reactive Qt and PySide6. Each example includes its imports, query, table and
selection handling. Both follow the status picker. Line numbers stay out of
copied code. Switching languages
keeps each pane’s scroll position and leaves the results and selection intact.

The demo runs Scheme and reads `tasks.py` as text. Copy either example to
run it separately with live credentials. Python uses `SHOTGUN_URL`,
`SHOTGUN_SCRIPT_NAME` and `SHOTGUN_SCRIPT_API_KEY`. The standalone
`tasks.py` defaults to all statuses. The demo itself defaults to offline samples.

**Run query** calls `(find sg task-query)` synchronously in live mode.
Offline mode reads sample data. The demo checks the returned Task entities
and their unique IDs before setting the reactive `tasks`.

The table binds directly to `(rows tasks)`. Each column reads a named field,
such as `(task 'content)` or `(task 'sg_status_list)`. The table uses
`(key entity-id)` so selecting a Task survives sorting and refreshing.
The detail card looks up the selected ID in the current results. If the Task
disappears after filtering, the selection clears.

The walkthrough shows the live query and a short `link-name` example for
Project and Shot / Asset. In the app, `pulse.sld` also handles empty names
and null fields. It tries the linked name, code and numeric ID in order.
Missing links and dates display as an em dash. Assignees display as a list
of names. Only the display values are formatted. The Tasks keep their
original fields.

## Async/Await

Switch between **Scheme** and **Python** to see two ways to keep a click counter
responsive while requesting up to 20 Task IDs. Switching languages changes
only the code pane. The running query and click count stay intact.

```scheme
(define pending (async (find sg task-query)))
(set! tasks (await pending))
```

`async` starts the query in the background. In a Reactive Qt signal handler,
`await` pauses that handler while Qt keeps processing clicks. When the query
finishes, the handler resumes on the UI thread and updates the task count.
The demo adds a two-second delay only when using sample data.

The Python example in `async_tasks.py` runs the same query with PySide6’s
`QThreadPool`. It uses `QTimer.singleShot` with the window as context to
update the count on the UI thread. Like `tasks.py`, it runs independently
with live script credentials. The interactive demo runs Scheme.

## Writing Data

The Scheme example calls `update!` with a Task and the changed field.
It assigns the returned entity to the reactive `task` so the label updates.
The original entity keeps its previous status.

```scheme
(set! task (update! sg task `((sg_status_list . ,status))))
```

Both examples simulate the ShotGrid response in memory, even with `--live`.
The sample is independent of the query tabs and resets when the app closes.
You can run either example separately without credentials.

```sh
uv run --no-env-file ocotillo write_task.scm
uv run --no-env-file python write_task.py
```

## Bounds and limitations

- Each query reads at most 20 Tasks per request. **Basic Usage** sorts by
  most recently updated first, with ID as a tie-breaker. **Async/Await**
  requests only IDs. Each tab runs one read at a time. The app uses no
  pagination and persists no records to disk.
- Live queries select standard Task fields. Adapt the field list and display
  expressions together if your site uses a different schema.
- The ShotGrid client uses `timeout_secs = 12` and `max_rpc_attempts = 1`.
  The timeout applies per transport operation. A slow request on **Basic Usage**
  pauses the UI until the call returns.

## Validation (offline, no credentials needed)

```sh
uv lock --check
uv sync --locked --check
QT_QPA_PLATFORM=offscreen uv run --no-env-file --frozen --no-sync ocotillo test_pulse.scm
QT_QPA_PLATFORM=offscreen uv run --no-env-file --frozen --no-sync ocotillo main.scm --check
QT_QPA_PLATFORM=offscreen uv run --no-env-file --frozen --no-sync ocotillo main.scm --smoke
QT_QPA_PLATFORM=offscreen uv run --no-env-file --frozen --no-sync ocotillo main.scm --dev --smoke
```

The `--no-env-file` flag prevents uv from loading dotenv values. The checks
run with generated data and make zero live requests.

`test_pulse.scm` verifies Task fields, link formatting, unique IDs, limits, and sample data.
`--check` compiles the Shotgun DSL queries offline. `--smoke` drives the actual
Run query button, selects a returned task, sorts the table, and checks that a
filter can clear the selected task. It also checks that the window starts
maximized, clicks the counter while the query is pending, and verifies
that the task count updates without resetting the counter. It checks that
the sample status changes only on save and survives a tab switch.

For the normal credential-free interactive demo (offline by default):

```sh
uv run --no-env-file ocotillo main.scm
```
