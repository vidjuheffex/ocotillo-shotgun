import asyncio

from PySide6 import QtAsyncio
from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton, QSpinBox,
    QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
status = QLabel()
project_id = QSpinBox()
project_id.setRange(1, 2147483647)
load = QPushButton("Load activity")
table = QTableWidget(0, 3)
table.setHorizontalHeaderLabels(["Action", "Record", "By"])
table.setEditTriggers(QTableWidget.NoEditTriggers)


def name(record):
    """Read the display name of a populated link."""
    if not record:
        return "—"
    return (record.get("name") or record.get("code")
            or record.get("content") or "—")


async def load_activity():
    """Show the latest events in server order."""
    if not load.isEnabled():
        return
    for control in (load, project_id):
        control.setEnabled(False)
    status.setText("Loading…")
    try:
        stream = await asyncio.to_thread(
            sg.activity_stream_read, "Project", project_id.value(), limit=10
        )
        events = stream["updates"]
        table.setRowCount(len(events))
        for row, event in enumerate(events):
            values = (
                event["update_type"],
                name(event.get("primary_entity")),
                name(event.get("created_by")),
            )
            for col, value in enumerate(values):
                table.setItem(row, col, QTableWidgetItem(value))
    except Exception:
        status.setText("Request failed. Try again.")
    else:
        status.clear()
    finally:
        for control in (load, project_id):
            control.setEnabled(True)


load.clicked.connect(lambda: asyncio.create_task(load_activity()))
for widget in (QLabel("Project ID"), project_id, load, table):
    layout.addWidget(widget)
layout.addWidget(status)
window.show()
QtAsyncio.run()
