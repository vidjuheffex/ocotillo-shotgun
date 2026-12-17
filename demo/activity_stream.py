from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton, QSpinBox,
    QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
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


def load_activity():
    """Show the latest events in server order."""
    stream = sg.activity_stream_read(
        "Project", project_id.value(), limit=10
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


load.clicked.connect(load_activity)
for widget in (QLabel("Project ID"), project_id, load, table):
    layout.addWidget(widget)
window.show()
app.exec()
