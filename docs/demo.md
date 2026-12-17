# Shotgun Demo

Explore the same ShotGrid operations in Scheme and Python. The demo uses
[Ocotillo Reactive](https://vidjuheffex.github.io/ocotillo-reactive/) and
PySide6 in a separate environment. Only the first two tabs can read from
a live site. All writes use local data.

From the repository root, run

```sh
cd demo
uv run --locked --no-env-file ocotillo main.scm --offline
```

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

## Run with live reads

Configure [credentials](authentication.md) in `demo/.env`. From the
`demo/` directory, run `uv run --locked --no-env-file ocotillo main.scm --live`.
The app connects when you run a query.

## Compare the source

| Tab | Scheme program | Python comparison |
| --- | --- | --- |
| Basic Usage | [tasks.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/tasks.scm) | [tasks.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/tasks.py) |
| Async/Await | [async_tasks.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/async_tasks.scm) | [async_tasks.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/async_tasks.py) |
| Writing Data | [write_task.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/write_task.scm) | [write_task.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/write_task.py) |
| Batch Writes | [batch_tasks.scm](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/batch_tasks.scm) | [batch_tasks.py](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/demo/batch_tasks.py) |

## Batch writes

The fourth tab submits three requests together. Compare the request order
with the results and inspect the updated records. See [Batch writes](writes.md#batch-writes)
for the transaction semantics and the [demo guide](https://github.com/vidjuheffex/ocotillo-shotgun/tree/main/demo)
for live reload, standalone examples and troubleshooting.
