from demo_client import sg
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

# Request up to 20 tasks, newest updates first.
task_query = dict(
    entity_type="Task",
    filters=[["sg_status_list", "is", "ip"]],
    fields=[
        "id", "content", "sg_status_list", "project",
        "entity", "task_assignees",
        "due_date", "updated_at",
    ],
    order=[
        {"field_name": "updated_at", "direction": "desc"},
        {"field_name": "id", "direction": "desc"},
    ],
    limit=20,
)


def text(value):
    """Format links, people and table cells."""
    if isinstance(value, dict):
        return value["name"]
    if isinstance(value, list):
        return ", ".join(map(text, value)) or "—"
    return str(value) if value else "—"


app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
run = QPushButton("Run Query for In Progress Tasks")
table = QTableWidget(0, 4)
table.setHorizontalHeaderLabels([
    "Task", "Status", "Project", "Shot / Asset",
])
table.setSelectionBehavior(QTableWidget.SelectRows)
table.setSelectionMode(QTableWidget.SingleSelection)
table.setEditTriggers(QTableWidget.NoEditTriggers)
header = table.horizontalHeader()
header.setSortIndicator(-1, Qt.AscendingOrder)

detail = QLabel()
detail.setTextFormat(Qt.PlainText)
detail.setWordWrap(True)
layout.addWidget(run)
layout.addWidget(table)
layout.addWidget(QLabel("Selected task"))
layout.addWidget(detail)


def selected_task():
    """Read the Task stored in the selected row."""
    rows = table.selectionModel().selectedRows()
    return rows[0].data(Qt.UserRole) if rows else None


def update_detail():
    """Show the current Task or clear the detail card."""
    task = selected_task()
    if not task:
        detail.setText(
            "Click a result to see its details here."
        )
        return

    detail.setText(
        f"{task['content']} · Task #{task['id']}\n"
        f"{text(task['project'])} / "
        f"{text(task['entity'])}"
        f" · Status {task['sg_status_list']}\n"
        f"Assignees {text(task['task_assignees'])}"
        f" · Due {task['due_date'] or '—'}"
        f" · Updated {task['updated_at']:%Y-%m-%d}"
    )


def run_query():
    """Restore the selected Task after a refresh."""
    tasks = sg.find(**task_query)
    previous = selected_task()
    restore = None
    fields = (
        "content", "sg_status_list", "project", "entity",
    )

    # Wait until the rows are complete before sorting.
    with QSignalBlocker(table):
        table.setSortingEnabled(False)
        table.clearContents()
        table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            for col, key in enumerate(fields):
                cell = text(task[key])
                item = QTableWidgetItem(cell)
                table.setItem(row, col, item)

            # Keep the Task with its row when sorting.
            item = table.item(row, 0)
            item.setData(Qt.UserRole, task)
            if previous and previous["id"] == task["id"]:
                restore = item

        table.setSortingEnabled(True)
        if restore is not None:
            table.selectRow(restore.row())

    update_detail()


# Update the labels on selection and query changes.
run.clicked.connect(run_query)
table.itemSelectionChanged.connect(update_detail)
update_detail()
window.resize(720, 520)
window.show()
app.exec()
