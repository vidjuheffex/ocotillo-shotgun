"""Connection and local data for the Shotgun examples."""

import os
import sys
from pathlib import Path
from threading import Lock, current_thread, local, main_thread
from time import sleep

from dotenv import load_dotenv
from shotgun_api3 import Shotgun

from demo_data import SampleReads, initial_task, obsolete_task

DEMO_ROOT = Path(__file__).resolve().parent


class DemoClient:
    """Provide the SDK calls used by the examples. Writes always stay local."""

    def __init__(self, connect=None, resolve=None):
        self.connect = connect
        self.resolve = resolve
        self.lock = Lock()
        self.client = None
        self.readers = local()
        self.batch_tasks = {task["id"]: task for task in (initial_task, obsolete_task)}

        self.local = SampleReads()
        self.created = {}
        self.retired = set()
        self.assignees = {person["id"]: person for person in initial_task["task_assignees"]}
        self.custom_fields = {}
        self.files = {}
        self.thumbnails = {}

    def reader(self, delay=0.2):
        """Keep the UI and background requests on separate SDK connections."""
        background = current_thread() is not main_thread()
        if self.connect:
            if self.resolve:
                # Live Scheme examples share one identity, including its 2FA exchange.
                with self.lock:
                    if self.client is None:
                        self.client = self.connect()
                return self.resolve(self.client)
            # Standalone Python examples don't run in an Ocotillo session.
            if not hasattr(self.readers, "client"):
                self.readers.client = self.connect()
            return self.readers.client
        if background:
            sleep(delay)
        return self.local

    def find(self, *args, **options):
        # Leave time to use the click counter in the Async/Await lesson.
        delay = 2 if options.get("limit") == 20 else 0.2
        return self.reader(delay).find(*args, **options)

    def text_search(self, *args, **options):
        return self.reader().text_search(*args, **options)

    def summarize(self, *args, **options):
        return self.reader().summarize(*args, **options)

    def note_thread_read(self, *args, **options):
        return self.reader().note_thread_read(*args, **options)

    def activity_stream_read(self, *args, **options):
        return self.reader().activity_stream_read(*args, **options)

    def schema_field_read(self, kind, field_name=None):
        """Keep the schema editor's readback on the same local field."""
        if field_name in self.custom_fields:
            return {field_name: self.custom_fields[field_name]}
        if field_name is None:
            return self.reader().schema_field_read(kind)
        return self.reader().schema_field_read(kind, field_name)

    def schema_field_create(self, kind, data_type, display_name):
        name = "sg_" + display_name.lower().replace(" ", "_")
        self.custom_fields[name] = {
            "name": {"value": display_name}, "data_type": {"value": data_type},
        }
        return name

    def schema_field_update(self, kind, name, data):
        self.custom_fields[name].update({key: {"value": value} for key, value in data.items()})
        return True

    def schema_field_delete(self, kind, name):
        del self.custom_fields[name]
        return True

    def create(self, kind, data, return_fields):
        task_id = 2001 + len(self.created)
        task = {"type": kind, "id": task_id, "sg_status_list": "wtg", **data}
        self.created[task_id] = task
        return {key: task[key] for key in ("type", "id", *return_fields)}

    def delete(self, kind, task_id):
        if task_id not in self.created or task_id in self.retired:
            return False
        self.retired.add(task_id)
        return True

    def revive(self, kind, task_id):
        if task_id not in self.retired:
            return False
        self.retired.remove(task_id)
        return True

    def update(self, kind, task_id, fields, multi_entity_update_modes=None):
        """Apply the requested link change without modifying the shared Task."""
        if multi_entity_update_modes:
            mode = multi_entity_update_modes["task_assignees"]
            for link in fields["task_assignees"]:
                if mode == "add":
                    self.assignees[link["id"]] = {**link, "name": "Alex"}
                elif mode == "remove":
                    self.assignees.pop(link["id"], None)
            fields = {"task_assignees": list(self.assignees.values())}
        return {**initial_task, "type": kind, "id": task_id, **fields}

    def upload(self, kind, record_id, path):
        """Store a copy of the local file in memory for the download example."""
        attachment = 456 + len(self.files)
        self.files[attachment] = (DEMO_ROOT / path).read_bytes()
        return attachment

    def get_attachment_download_url(self, attachment):
        return f"https://demo.invalid/file_serve/attachment/{attachment['id']}"

    def download_attachment(self, attachment):
        return self.files[attachment["id"]]

    def upload_thumbnail(self, kind, record_id, path):
        attachment = self.upload(kind, record_id, path)
        self.thumbnails[kind, record_id] = attachment
        return attachment

    def share_thumbnail(self, entities, source_entity):
        attachment = self.thumbnails[source_entity["type"], source_entity["id"]]
        for target in entities:
            self.thumbnails[target["type"], target["id"]] = attachment
        return attachment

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
