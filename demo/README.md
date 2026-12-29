# Shotgun Demo

Compare 16 working ShotGrid examples in Ocotillo Scheme and Python.
The viewer runs the Scheme source you see. Use the language tabs to compare
the equivalent standalone Python program without resetting the example.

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

Use Python **3.12–3.15** and [uv](https://docs.astral.sh/uv/).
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

The real `(shotgun)` library accepts these environment **names**:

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
In live mode, **Reads** connects on the first request. Use Note and Project
IDs from your site. **Local Writes** always uses sample data, including
schema changes, uploads and thumbnail sharing. No write contacts the site.
`--check` and `--smoke` always run offline.

If a live query fails, check authentication, permissions and the requested
fields. Restart after changing credentials.

## Running the examples

The viewer displays each Scheme file and loads it into a separate Scheme
environment. All tabs share the viewer's Qt libraries. Reactive Qt's `present-ui` lets the
viewer embed the application's widget alongside the source. The viewer owns
navigation, the code editor, headings and the surrounding frame.

| Tab | Scheme program | Python comparison |
| --- | --- | --- |
| Basic Usage | [tasks.scm](tasks.scm) | [tasks.py](tasks.py) |
| Async/Await | [async_tasks.scm](async_tasks.scm) | [async_tasks.py](async_tasks.py) |
| Task Pages | [task_pages.scm](task_pages.scm) | [task_pages.py](task_pages.py) |
| Latest Versions | [latest_versions.scm](latest_versions.scm) | [latest_versions.py](latest_versions.py) |
| Text Search | [search_records.scm](search_records.scm) | [search_records.py](search_records.py) |
| Summaries | [task_summary.scm](task_summary.scm) | [task_summary.py](task_summary.py) |
| Note Threads | [note_thread.scm](note_thread.scm) | [note_thread.py](note_thread.py) |
| Activity Stream | [activity_stream.scm](activity_stream.scm) | [activity_stream.py](activity_stream.py) |
| Task Fields | [task_fields.scm](task_fields.scm) | [task_fields.py](task_fields.py) |
| Writing Data | [write_task.scm](write_task.scm) | [write_task.py](write_task.py) |
| Task Lifecycle | [task_lifecycle.scm](task_lifecycle.scm) | [task_lifecycle.py](task_lifecycle.py) |
| Assignees | [assignees.scm](assignees.scm) | [assignees.py](assignees.py) |
| Batch Writes | [batch_tasks.scm](batch_tasks.scm) | [batch_tasks.py](batch_tasks.py) |
| Edit Schema | [edit_field.scm](edit_field.scm) | [edit_field.py](edit_field.py) |
| Attachments | [attachments.scm](attachments.scm) | [attachments.py](attachments.py) |
| Thumbnails | [thumbnails.scm](thumbnails.scm) | [thumbnails.py](thumbnails.py) |

The Scheme examples use `(prefix (shotgun) sg:)` so you can see
which calls come from Shotgun. In Basic Usage, `sg:find` queries Shotgun
and `find` from `(scheme list)` looks up the selected task locally.

Read examples share a client in the viewer. Each write example has its own in-memory client. The Scheme library
[`(shotgun-demo)`](shotgun-demo.sld) and Python module
[`demo_client`](demo_client.py) handle connection setup, offline data and
the delay for background reads. [demo_data.py](demo_data.py) supplies the offline responses. The client always keeps writes local.

Run any example on its own from this directory. Both languages default to
offline data. Append `--live` to a read example to query ShotGrid.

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
The example uses `sg:entity-display-name` from `(shotgun)` for linked
records and assignees. It displays `"—"` when a link has no loaded name or code.

## Async/Await

Switch between **Scheme** and **Python** to see two ways to keep a click counter
responsive while requesting up to 20 Task IDs. Switching languages changes
only the code pane. The running query and click count stay intact.

`async` starts the query in the background. In a Reactive Qt signal handler,
`await` pauses that handler while Qt keeps processing clicks. When the query
finishes, the handler resumes on the UI thread and updates the task count.
The demo adds a two-second delay only when using sample data.

The Run query button stays disabled until the request finishes. Ocotillo
can reuse an idle worker and its connection. A later click can also run on
a different worker. See [connection reuse](../docs/authentication.md#using-the-same-client-from-multiple-workers)
for an optional limit across multiple requests.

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

## More examples to try

- **Task Pages** returns five records at a time. Change the page, then click
  **Load page**. With sample data, excluding archived projects removes
  Night Signal. Retired records have their own pages.
- **Latest Versions** compares the six recent sample Versions with the three
  that remain after the `LATEST` preset keeps one per Shot.
- **Text Search** searches Assets and in-progress Tasks. Search for
  `Layout` and then `Lighting`. The latter matches the rig but excludes the
  review Task because of its status.
- **Summaries** counts all 32 sample Tasks and groups them by Project and
  status in one call.
- **Note Threads** shows the Note, Attachment and Reply for ID 123 or 124.
  **Activity Stream** shows the latest ten events for Project 1 or 2.
- **Task Fields** shows the names, labels and data types returned by the site.
  In **Edit Schema**, rename a local field and watch its internal name stay the same.
- **Task Lifecycle** requests a name and status on create, then retires
  and revives the same Task. **Assignees** changes one link at a time.
- **Attachments** uploads [review.txt](review.txt) into memory. Download it
  to see its contents. **Thumbnails** uploads the Ocotillo logo once, then
  shares the same image between a Version and a Shot.

**Basic Usage** runs synchronously. From **Async/Await** onward, every
ShotGrid read runs in the background in both languages. You can switch tabs
while a query runs and retry a failed request. Simulated writes stay local.

Click **Reset demo** to restore just the current example, including its
inputs, results and simulated edits. The viewer keeps your language selection.
An outstanding request can still finish, but its result is discarded.
Relaunch a standalone example to reset it.

## Validation

Run `make test-demo` from the repository root. It checks the Scheme examples,
clicks through the new standalone Python programs and runs the viewer in
normal and development mode with Qt offscreen. The tests compare all 32
source panes with their files and check interactions on all 16 tabs.
No credentials are needed.
