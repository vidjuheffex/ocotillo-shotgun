# Shotgun Demo

An **Ocotillo Scheme** walkthrough for the Shotgun query DSL and
Reactive Qt. The window opens maximized on **Basic Usage**. This demo follows
a Task query from Scheme to the results table and the selected task's details.
The **Async/Await** tab shows how a click counter stays responsive during a query.

## What to try

1. Click **Run Query for In Progress Tasks** to populate the table.
2. Switch between **Scheme** and **Python** to compare the same status filter.
3. Click a task to see its project, shot or asset, assignees and dates.
   Sort the table or rerun the query to see the selection follow the task ID.
4. In **Async/Await**, click **Run query** and then **Add one** a few times.
   Each click increases the counter immediately. The sample query takes two
   seconds, then the task count updates independently.
5. In **Writing Data**, choose **Final** for Matchmove. The saved status stays
   **ip** until you click **Save status**. Switch languages to compare
   how each example uses the returned Task.
6. In **Batch Writes**, review the three changes and click **Run batch**.
   Compare the results with the order of the requests.

## Setup

Use Python **3.12–3.14** and [uv](https://docs.astral.sh/uv/).
Run these commands from `ocotillo-shotgun/demo/`.

```sh
uv sync --locked
uv run --locked --no-env-file ocotillo main.scm --offline
```

The demo has its own `pyproject.toml`, `uv.lock` and `.venv`. It installs
Ocotillo Scheme, Reactive and Reactive Qt from PyPI. The parent Shotgun
package is editable, so local changes are visible in the demo.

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
keeps uv from pre-loading dotenv values. Shotgun loads them on the first query.

```sh
cp .env.example .env   # edit .env with your private credentials
uv run --no-env-file ocotillo main.scm --live
```

Reactive's live host supports the same UI in development mode. The `main.scm`
entry point dispatches to the live host when `--dev` is the first argument or
`SHOTGUN_DEMO_DEV=1`; otherwise it runs the regular application. Use these
commands from this directory:

```sh
uv run --no-env-file ocotillo main.scm --dev
uv run --no-env-file ocotillo main.scm --dev --offline
uv run --no-env-file ocotillo main.scm --dev --live
SHOTGUN_DEMO_DEV=1 uv run --no-env-file ocotillo main.scm --offline
```

The **λ** button at the bottom right of the development window shows build
diagnostics and offers **Restart with fresh state**. The live host watches
`app.scm`, its imported libraries and the viewer stylesheet. The standalone
examples are read when the viewer builds. After editing a standalone example,
restart the viewer to load the new code. The old `dev.scm` entry point
remains a compatibility alias for `main.scm`.

The app is offline by default. Pass `--offline` to select sample mode explicitly.
In live mode, **Basic Usage** and **Async/Await** each initialize their own
client on the first query. **Writing Data** and **Batch Writes** always
use local samples. `--check` and `--smoke` always run offline.

If a live query fails, check the authentication settings, site access and
permissions for the standard Task fields. Restart after changing credentials.

## Running the examples

The viewer reads each Scheme file once, displays that text and runs the
same text in its own Ocotillo session. Reactive Qt's `present-ui` lets the
viewer embed the application's widget alongside the source. The viewer owns
navigation, the code editor, headings and the surrounding frame.

| Tab | Scheme program | Python comparison |
| --- | --- | --- |
| Basic Usage | [tasks.scm](tasks.scm) | [tasks.py](tasks.py) |
| Async/Await | [async_tasks.scm](async_tasks.scm) | [async_tasks.py](async_tasks.py) |
| Writing Data | [write_task.scm](write_task.scm) | [write_task.py](write_task.py) |
| Batch Writes | [batch_tasks.scm](batch_tasks.scm) | [batch_tasks.py](batch_tasks.py) |

The Scheme examples use `(prefix (ocotillo shotgun) sg:)` so you can see
which calls come from Shotgun. In Basic Usage, `sg:find` queries Shotgun
and `find` from `(scheme list)` looks up the selected task locally.

Each example imports a ready-to-use `sg` client. The Scheme library
[`(shotgun-demo)`](shotgun-demo.sld) and Python module
[`demo_client`](demo_client.py) handle connection setup, offline data and
the delay for background reads. The client always keeps writes local.

Run any example on its own from this directory. Both languages default to
offline data. Append `--live` to either read example to query ShotGrid.

```sh
uv run --no-env-file ocotillo tasks.scm
uv run --no-env-file ocotillo async_tasks.scm
uv run --no-env-file python tasks.py
uv run --no-env-file python async_tasks.py
```

Switching languages preserves each pane’s scroll position and the running
Scheme example. Python files are displayed verbatim and run separately.
With `--live`, the Python read examples use script credentials from `SHOTGUN_URL`,
`SHOTGUN_SCRIPT_NAME` and `SHOTGUN_SCRIPT_API_KEY`.

## Basic Usage

The query filters Tasks with `(sg:where (= sg_status_list "ip"))` and requests
up to 20 records, most recently updated first. **Run Query for In Progress Tasks**
calls `(sg:find sg task-query)` synchronously. The returned list replaces `tasks`.

The table binds directly to `(rows tasks)`. Each column reads a named field,
such as `(task 'content)` or `(task 'sg_status_list)`. The table uses
`(key sg:entity-id)` so selecting a Task survives sorting and refreshing.
The detail label looks up the selected ID in the current results. If the Task
disappears after filtering, the selection clears.

The embedded examples inherit colors, fonts and control styling from the
viewer's `shotgun-demo.qss`. Standalone examples use Qt's default appearance.
The table keeps its default column widths and row numbers in both cases.
Basic Usage imports only the client `sg` from `(shotgun-demo)`.
The example uses `sg:entity-display-name` from `(ocotillo shotgun)` for linked
records and assignees. It displays `"—"` when a link has no loaded name or code.

## Async/Await

Switch between **Scheme** and **Python** to see two ways to keep a click counter
responsive while requesting up to 20 Task IDs. Switching languages changes
only the code pane. The running query and click count stay intact.

`async` starts the query in the background. In a Reactive Qt signal handler,
`await` pauses that handler while Qt keeps processing clicks. When the query
finishes, the handler resumes on the UI thread and updates the task count.
The demo adds a two-second delay only when using sample data.

The Python example in `async_tasks.py` uses `QtAsyncio.run()` from PySide6
Addons to run Python coroutines on Qt's event loop. Clicking **Run query**
schedules `load_tasks()`. It awaits `asyncio.to_thread(sg.find, ...)` so
the query runs on a worker and the label updates on the UI thread.
The interactive demo runs Scheme.

## Writing Data

The Scheme example calls `sg:update!` with a Task and the changed field.
It assigns the returned entity to the reactive `task` so the label updates.
The original entity keeps its previous status.

```scheme
(set! task (sg:update! sg task `((sg_status_list . ,status))))
```

Both examples simulate the ShotGrid response in memory, even with `--live`.
The sample is independent of the query tabs and resets when the app closes.
You can run either example separately without credentials.

```sh
uv run --no-env-file ocotillo write_task.scm
uv run --no-env-file python write_task.py
```

## Batch Writes

The Scheme example builds a list with `sg:create-request`, `sg:update-request`
and `sg:delete-request`. Switch to Python to see the equivalent SDK dictionaries.
Click **Run batch** to submit the list with `sg:batch!`. The preview changes
to show the new Lighting Task ID, Matchmove's saved status and whether
Temporary lighting was deleted.

The button disables after the batch runs. Restart the demo to reset the
sample. The batch runs entirely in memory, even with `--live`.

```sh
uv run --no-env-file ocotillo batch_tasks.scm
uv run --no-env-file python batch_tasks.py
```

## Bounds and limitations

- Each query reads at most 20 Tasks per request. **Basic Usage** sorts by
  most recently updated first, with ID as a tie-breaker. **Async/Await**
  requests only IDs. Each tab runs one read at a time. The app uses no
  pagination and persists no records to disk.
- Live queries select standard Task fields. Adapt the field list and display
  expressions together if your site uses a different schema.
- Both read examples use the default ShotGrid client settings and assume a
  successful query. A slow request in **Basic Usage** pauses the UI until
  it returns.

## Validation (offline, no credentials needed)

```sh
uv lock --check
uv sync --locked --check
QT_QPA_PLATFORM=offscreen uv run --no-env-file --frozen --no-sync ocotillo test_demo.scm
QT_QPA_PLATFORM=offscreen uv run --no-env-file --frozen --no-sync ocotillo main.scm --check
QT_QPA_PLATFORM=offscreen uv run --no-env-file --frozen --no-sync ocotillo main.scm --smoke
QT_QPA_PLATFORM=offscreen uv run --no-env-file --frozen --no-sync ocotillo main.scm --dev --smoke
```

The `--no-env-file` flag prevents uv from loading dotenv values. The checks
run with generated data and make zero live requests.

`test_demo.scm` checks field formatting, both local write examples and both read queries.
`--check` loads the queries from Basic Usage and Async/Await and verifies
their fields, filters, limits and offline results. `--smoke` clicks the
full-width query button, compares all eight code panes with the source files,
and checks that selection survives sorting and refreshing. It also checks that the window starts
maximized, clicks the counter while the query is pending, and verifies
that the task count updates without resetting the counter. It checks that
the sample status changes only on save and survives a tab switch. It also runs
the batch and checks all three results after switching tabs.

For the normal credential-free interactive demo (offline by default):

```sh
uv run --no-env-file ocotillo main.scm
```
