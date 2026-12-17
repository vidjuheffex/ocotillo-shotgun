"""Offline responses for the reads used in the Shotgun demo."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta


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


def sample_versions():
    """Build two revisions per Shot in chronological order."""
    versions = []
    for revision in (1, 2):
        for task in sample_tasks()[:3]:
            shot = task["entity"]
            versions.append({
                "type": "Version", "id": len(versions) + 1, "entity": shot,
                "code": f"{shot['name']}_v{revision:03}", "created_at": len(versions),
            })
    return versions


class SampleReads:
    """Model only the SDK reads shown in the standalone programs."""

    def find(self, entity_type, filters, fields, *, limit, order=None, page=1,
             retired_only=False, include_archived_projects=True, additional_filter_presets=None):
        """Filter and sort before applying the requested page and field selection."""
        if entity_type == "Version":
            rows = sample_versions()
            for preset in additional_filter_presets or []:
                assert preset == {"preset_name": "LATEST", "latest_by": "ENTITIES_CREATED_AT"}
                rows = list({row["entity"]["id"]: row for row in rows}.values())
        else:
            rows = sample_tasks()
            if retired_only:
                rows = [dict(row, id=900 + i, content="Old " + row["content"])
                        for i, row in enumerate(rows[:8])]
            if not include_archived_projects:
                rows = [row for row in rows if row["project"]["id"] != 2]
        for field, relation, value in filters:
            assert relation == "is"
            rows = [row for row in rows if row[field] == value]
        for spec in reversed(order or []):
            rows.sort(key=lambda row: row[spec["field_name"]],
                      reverse=spec["direction"] == "desc")
        start = (page - 1) * limit
        return [
            {key: row[key] for key in ("type", "id", *fields)}
            for row in rows[start:start + limit]
        ]

    def text_search(self, text, entity_types, *, limit):
        """Match the display name and honor the separate filter for each type."""
        records = [
            {"type": "Asset", "id": 1, "name": "Layout camera"},
            {"type": "Asset", "id": 2, "name": "Lighting rig"},
            *sample_tasks(),
        ]
        matches = []
        for record in records:
            kind = record["type"]
            name = record.get("name") or record["content"]
            if kind not in entity_types or text.casefold() not in name.casefold():
                continue
            if all(record[key] == value for key, _, value in entity_types[kind]):
                matches.append({"type": kind, "id": record["id"], "name": name})
        return {"matches": matches[:limit], "terms": text.split()}

    def summarize(self, entity_type, filters, summary_fields, *, grouping):
        """Group the same tasks that appear in the query examples."""
        assert summary_fields == [{"field": "id", "type": "count"}]
        assert [level["field"] for level in grouping] == ["project", "sg_status_list"]
        counts = defaultdict(Counter)
        tasks = sample_tasks()
        for task in tasks:
            counts[task["project"]["name"]][task["sg_status_list"]] += 1
        groups = []
        for name, statuses in sorted(counts.items()):
            project = next(task["project"] for task in tasks if task["project"]["name"] == name)
            groups.append({
                "group_name": name, "group_value": project, "summaries": {"id": statuses.total()},
                "groups": [
                    {"group_name": code, "group_value": code, "summaries": {"id": count}}
                    for code, count in sorted(statuses.items())
                ],
            })
        return {"summaries": {"id": len(tasks)}, "groups": groups}

    def note_thread_read(self, note_id, *, entity_fields):
        """Return the requested thread with the additional fields used by the viewer."""
        if note_id not in (123, 124):
            return []
        subject, note, reply = (
            ("Lighting review", "Can we soften the shadows?", "Updated in v002.")
            if note_id == 123 else
            ("Camera review", "Hold the last frame longer.", "Added eight frames.")
        )
        return [
            {"type": "Note", "id": note_id, "subject": subject, "content": note},
            {"type": "Attachment", "id": note_id + 100, "filename": f"review-{note_id}.png"},
            {"type": "Reply", "id": note_id + 200, "content": reply,
             "user": {"type": "HumanUser", "id": 2, "name": "Sam"}},
        ]

    def activity_stream_read(self, kind, project_id, *, limit):
        """Return newest events first for the selected Project."""
        updates = [
            {"id": task["id"], "update_type": "update" if i % 4 < 2 else "create",
             "primary_entity": {"type": "Task", "id": task["id"], "name": task["content"]},
             "created_by": task["task_assignees"][0]}
            for i, task in enumerate(reversed(sample_tasks()))
            if task["project"]["id"] == project_id
        ][:limit]
        return {"entity_type": kind, "entity_id": project_id, "updates": updates}

    def schema_field_read(self, kind):
        return {
            key: {"name": {"value": label}, "data_type": {"value": data_type}}
            for key, label, data_type in [
                ("content", "Task Name", "text"), ("sg_status_list", "Status", "status_list"),
                ("project", "Project", "entity"), ("entity", "Link", "entity"),
                ("task_assignees", "Assigned To", "multi_entity"), ("due_date", "Due Date", "date"),
            ]
        }
