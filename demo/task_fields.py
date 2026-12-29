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
inspect = QPushButton("Inspect Task fields")
table = QTableWidget(0, 3)
table.setHorizontalHeaderLabels(["Label", "Field", "Type"])
table.setEditTriggers(QTableWidget.NoEditTriggers)


async def inspect_fields():
    """Read labels and types from the schema descriptors."""
    if not inspect.isEnabled():
        return
    inspect.setEnabled(False)
    status.setText("Loading…")
    try:
        fields = await asyncio.to_thread(sg.schema_field_read, "Task")
        table.setRowCount(len(fields))
        for row, (name, field) in enumerate(fields.items()):
            values = (field["name"]["value"], name,
                      field["data_type"]["value"])
            for col, value in enumerate(values):
                table.setItem(row, col, QTableWidgetItem(value))
    except Exception:
        status.setText("Request failed. Try again.")
    else:
        status.clear()
    finally:
        inspect.setEnabled(True)


inspect.clicked.connect(lambda: asyncio.create_task(inspect_fields()))
layout.addWidget(inspect)
layout.addWidget(table)
layout.addWidget(status)
window.show()
QtAsyncio.run()
