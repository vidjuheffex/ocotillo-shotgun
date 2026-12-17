"""Connection and local data for the Shotgun examples."""

import os
import sys
from datetime import datetime, timedelta
from threading import current_thread, main_thread
from time import sleep

from dotenv import load_dotenv
from shotgun_api3 import Shotgun


def sample_tasks():
    """Build the Task records shared by the Scheme and Python examples."""
    updated = datetime.now().astimezone()
    names = (
        "Layout pass", "Animation polish", "Lighting review", "Compositing",
        "FX simulation", "Matchmove", "Editorial notes", "Final delivery",
    )
    statuses = ("ip", "rev", "wtg", "fin", "hld", "ip", "rev", "cmpt")
    projects = ("Desert Bloom", "Night Signal")
    artists = ("Alex", "Sam", "Morgan", "Riley")
    return [
        {
            "type": "Task",
            "id": 1000 + i,
            "content": names[i % len(names)],
            "sg_status_list": statuses[i % len(statuses)],
            "project": {"type": "Project", "id": 1 + i % 2, "name": projects[i % 2]},
            "entity": {"type": "Shot", "id": i + 1, "name": f"SH_{(i + 1) * 10}"},
            "task_assignees": [
                {"type": "HumanUser", "id": 1 + i % 4, "name": artists[i % 4]}
            ],
            "due_date": (updated.date() + timedelta(days=i % 9 - 3)).isoformat(),
            "updated_at": updated,
        }
        for i in range(32)
    ]


initial_task = sample_tasks()[29]
obsolete_task = {**initial_task, "id": 1032, "content": "Temporary lighting"}


class DemoClient:
    """Provide the SDK calls used by the examples. Writes always stay local."""

    def __init__(self, connect=None):
        self.connect = connect
        self.readers = {}
        self.batch_tasks = {task["id"]: task for task in (initial_task, obsolete_task)}

    def find(self, entity_type, filters, fields, *, limit, order=None):
        """Keep the UI and background requests on separate SDK connections."""
        background = current_thread() is not main_thread()
        if self.connect:
            if background not in self.readers:
                self.readers[background] = self.connect()
            options = {"order": order} if order else {}
            return self.readers[background].find(
                entity_type, filters, fields, limit=limit, **options
            )

        if background:
            sleep(2)
        rows = sample_tasks()
        for field, _, value in filters:
            rows = [row for row in rows if row[field] == value]
        for spec in reversed(order or []):
            rows.sort(
                key=lambda row: row[spec["field_name"]],
                reverse=spec["direction"] == "desc",
            )
        return [
            {key: row[key] for key in ("type", "id", *fields)}
            for row in rows[:limit]
        ]

    def update(self, kind, task_id, fields):
        """Return the edited Task without contacting a live site."""
        return {**initial_task, "type": kind, "id": task_id, **fields}

    def batch(self, requests):
        """Apply the example's Task writes locally once every operation succeeds."""
        tasks = self.batch_tasks.copy()
        results = []
        for request in requests:
            if request["entity_type"] != "Task":
                raise ValueError("The demo only supports Tasks")
            match request["request_type"]:
                case "create":
                    task_id = max(tasks, default=0) + 1
                    record = {"type": "Task", "id": task_id}
                    tasks[task_id] = {**record, **request["data"]}
                    results.append(record)
                case "update":
                    task_id = request["entity_id"]
                    tasks[task_id] = {**tasks[task_id], **request["data"]}
                    results.append({"type": "Task", "id": task_id, **request["data"]})
                case "delete":
                    results.append(tasks.pop(request["entity_id"], None) is not None)
                case _:
                    raise ValueError("Unknown batch operation")
        self.batch_tasks = tasks
        return results


def connect():
    """Open a live read connection for the standalone Python examples."""
    load_dotenv()
    return Shotgun(
        os.environ["SHOTGUN_URL"],
        script_name=os.environ["SHOTGUN_SCRIPT_NAME"],
        api_key=os.environ["SHOTGUN_SCRIPT_API_KEY"],
    )


sg = DemoClient(connect if "--live" in sys.argv and "--offline" not in sys.argv else None)
