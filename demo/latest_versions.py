import asyncio

from PySide6 import QtAsyncio
from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
status = QLabel()
recent = QPushButton("Recent versions")
latest = QPushButton("Latest per record")
table = QTableWidget(0, 2)
table.setHorizontalHeaderLabels(["Version", "Linked record"])
table.setEditTriggers(QTableWidget.NoEditTriggers)

preset = {
    "preset_name": "LATEST",
    "latest_by": "ENTITIES_CREATED_AT",
}


async def load(presets):
    """Optionally keep the newest Version per linked record."""
    if not recent.isEnabled():
        return
    for control in (recent, latest):
        control.setEnabled(False)
    status.setText("Loading…")
    try:
        versions = await asyncio.to_thread(
            sg.find, "Version", [], ["code", "entity"],
            order=[{"field_name": "created_at", "direction": "desc"}],
            limit=10, additional_filter_presets=presets,
        )
        table.setRowCount(len(versions))
        for row, version in enumerate(versions):
            link = version["entity"]
            name = link["name"] if link else "—"
            table.setItem(row, 0, QTableWidgetItem(version["code"]))
            table.setItem(row, 1, QTableWidgetItem(name))
    except Exception:
        status.setText("Request failed. Try again.")
    else:
        status.clear()
    finally:
        for control in (recent, latest):
            control.setEnabled(True)


recent.clicked.connect(lambda: asyncio.create_task(load([])))
latest.clicked.connect(lambda: asyncio.create_task(load([preset])))
for widget in (recent, latest, table):
    layout.addWidget(widget)
layout.addWidget(status)
window.show()
QtAsyncio.run()
