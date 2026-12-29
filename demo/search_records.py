import asyncio

from PySide6 import QtAsyncio
from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
status = QLabel()
term = QLineEdit("Layout")
search_button = QPushButton("Search assets and in-progress tasks")
results = QPlainTextEdit()
results.setReadOnly(True)


async def search():
    """Search both types with a filter specific to Tasks."""
    if not search_button.isEnabled():
        return
    for control in (search_button, term):
        control.setEnabled(False)
    status.setText("Loading…")
    try:
        response = await asyncio.to_thread(
            sg.text_search, term.text(),
            {"Asset": [], "Task": [["sg_status_list", "is", "ip"]]},
            limit=10,
        )
        lines = [
            f"{record['type']} · {record['name']} · #{record['id']}"
            for record in response["matches"]
        ]
        results.setPlainText("\n".join(lines) or "No matches")
    except Exception:
        status.setText("Request failed. Try again.")
    else:
        status.clear()
    finally:
        for control in (search_button, term):
            control.setEnabled(True)


term.textChanged.connect(
    lambda text: search_button.setEnabled(len(text) >= 3)
)
search_button.clicked.connect(lambda: asyncio.create_task(search()))
for widget in (term, search_button, results):
    layout.addWidget(widget)
layout.addWidget(status)
window.show()
QtAsyncio.run()
