import asyncio

from PySide6 import QtAsyncio
from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QLabel, QPushButton, QSpinBox,
    QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
status = QLabel()
page = QSpinBox()
page.setMinimum(1)
retired = QCheckBox("Retired tasks only")
archived = QCheckBox("Include archived projects")
archived.setChecked(True)
load = QPushButton("Load page")
table = QTableWidget(0, 3)
table.setHorizontalHeaderLabels(["ID", "Task", "Project"])
table.setEditTriggers(QTableWidget.NoEditTriggers)


async def load_page():
    """Request one page with a stable sort order."""
    if not load.isEnabled():
        return
    for control in (load, page, retired, archived):
        control.setEnabled(False)
    status.setText("Loading…")
    try:
        tasks = await asyncio.to_thread(
            sg.find, "Task", [], ["content", "project"],
            order=[{"field_name": "id", "direction": "asc"}],
            limit=5, page=page.value(),
            retired_only=retired.isChecked(),
            include_archived_projects=archived.isChecked(),
        )
        table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            project = task["project"]
            values = (str(task["id"]), task["content"],
                      project["name"] if project else "—")
            for col, value in enumerate(values):
                table.setItem(row, col, QTableWidgetItem(value))
    except Exception:
        status.setText("Request failed. Try again.")
    else:
        status.clear()
    finally:
        for control in (load, page, retired, archived):
            control.setEnabled(True)


load.clicked.connect(lambda: asyncio.create_task(load_page()))
for widget in (QLabel("Page"), page, retired, archived, load, table):
    layout.addWidget(widget)
layout.addWidget(status)
window.show()
QtAsyncio.run()
