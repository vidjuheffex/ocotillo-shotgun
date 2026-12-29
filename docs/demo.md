# Shotgun Demo

Compare 16 ShotGrid examples in Scheme and Python. The demo uses
[Ocotillo Reactive](https://vidjuheffex.github.io/ocotillo-reactive/) and
PySide6 in a separate environment. The viewer runs the displayed Scheme program.
Switch to Python to see the equivalent standalone example.

From the repository root, run

```sh
cd demo
uv run --locked --no-env-file ocotillo main.scm --offline
```

## Reads

| Example | What to try offline |
| --- | --- |
| Basic Usage | Run the query, select a Task and sort the table. Selection follows its ID. |
| Async/Await | Click **Add one** while the two-second sample query runs. |
| [Task Pages](queries.md#pages-retired-records-and-archived-projects) | Change the page number, hide archived projects or request retired Tasks. |
| [Latest Versions](queries.md#filter-presets) | Compare six recent Versions with the latest one for each of three Shots. |
| [Text Search](text-search.md) | Search for `Layout` and `Lighting`. The status filter applies only to Tasks. |
| [Summaries](summaries.md) | Count Tasks by Project and status in a single request. |
| [Note Threads](activity.md) | Load Note 123 or 124 with its replies and attachments. |
| [Activity Stream](activity.md) | Compare recent events for Projects 1 and 2. |
| [Task Fields](schema.md) | Match display labels to internal field names and data types. |

**Basic Usage** runs synchronously. Starting with **Async/Await**, all reads
run in the background using Scheme’s `async` and `await` or Python’s
`asyncio.to_thread` with QtAsyncio. You can switch tabs while waiting
and retry a failed read.

**Reset demo** restores the current example’s inputs, results and local edits.
Other tabs and the selected source language stay as they were. A pending
request can finish, but the viewer ignores its result.

To limit concurrent work across several requests,
see [connection reuse](authentication.md#using-the-same-client-from-multiple-workers).

## Local writes

These examples run in memory even with live reads enabled.

| Example | What to try |
| --- | --- |
| [Writing Data](writes.md) | Choose a status, then save it to update the Task. |
| [Task Lifecycle](writes.md) | Create a Task with return fields, retire it and revive it. |
| [Assignees](writes.md#adding-and-removing-links) | Add Alex and remove Alex while keeping Sam assigned. |
| [Batch Writes](writes.md#batch-writes) | Compare the three results with the order of the requests. |
| [Edit Schema](schema.md#schema-editing) | Rename a field while keeping its internal name, then delete it. |
| [Attachments](files.md) | Upload the sample review and download it as text. |
| [Thumbnails](files.md#thumbnails) | Share a Version thumbnail with a Shot without uploading it again. |

## Run with live reads

Configure [credentials](authentication.md) in `demo/.env`. From the
`demo/` directory, run `uv run --locked --no-env-file ocotillo main.scm --live`.
The app connects on the first request under **Reads**. Enter Note and
Project IDs from your site in place of the sample IDs.

## Compare the source

| Tab | Scheme program | Python comparison |
| --- | --- | --- |
| Basic Usage | [tasks.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/tasks.scm) | [tasks.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/tasks.py) |
| Async/Await | [async_tasks.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/async_tasks.scm) | [async_tasks.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/async_tasks.py) |
| Task Pages | [task_pages.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/task_pages.scm) | [task_pages.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/task_pages.py) |
| Latest Versions | [latest_versions.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/latest_versions.scm) | [latest_versions.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/latest_versions.py) |
| Text Search | [search_records.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/search_records.scm) | [search_records.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/search_records.py) |
| Summaries | [task_summary.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/task_summary.scm) | [task_summary.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/task_summary.py) |
| Note Threads | [note_thread.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/note_thread.scm) | [note_thread.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/note_thread.py) |
| Activity Stream | [activity_stream.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/activity_stream.scm) | [activity_stream.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/activity_stream.py) |
| Task Fields | [task_fields.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/task_fields.scm) | [task_fields.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/task_fields.py) |
| Writing Data | [write_task.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/write_task.scm) | [write_task.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/write_task.py) |
| Task Lifecycle | [task_lifecycle.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/task_lifecycle.scm) | [task_lifecycle.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/task_lifecycle.py) |
| Assignees | [assignees.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/assignees.scm) | [assignees.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/assignees.py) |
| Batch Writes | [batch_tasks.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/batch_tasks.scm) | [batch_tasks.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/batch_tasks.py) |
| Edit Schema | [edit_field.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/edit_field.scm) | [edit_field.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/edit_field.py) |
| Attachments | [attachments.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/attachments.scm) | [attachments.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/attachments.py) |
| Thumbnails | [thumbnails.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/thumbnails.scm) | [thumbnails.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/thumbnails.py) |

See the [demo guide](https://github.com/vidjuheffex/ocotillo-shotgun/tree/main/demo)
for live reload, standalone examples and troubleshooting.
