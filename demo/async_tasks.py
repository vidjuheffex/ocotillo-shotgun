import asyncio

from demo_client import sg
from PySide6 import QtAsyncio
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton, QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
tasks = QLabel("Tasks returned · 0")
run = QPushButton("Run query")
clicks = 0
counter = QLabel("Clicks · 0")
add = QPushButton("Add one")


async def load_tasks():
    """Keep Qt responsive while Shotgun runs on a worker."""
    if not run.isEnabled():
        return
    run.setEnabled(False)
    tasks.setText("Loading tasks…")
    try:
        result = await asyncio.to_thread(
            sg.find, "Task", [], ["id"], limit=20
        )
        tasks.setText(f"Tasks returned · {len(result)}")
    except Exception:
        tasks.setText("Request failed. Try again.")
    finally:
        run.setEnabled(True)


def increment():
    """Count clicks while the request is in progress."""
    global clicks
    clicks += 1
    counter.setText(f"Clicks · {clicks}")


run.clicked.connect(lambda: asyncio.create_task(load_tasks()))
add.clicked.connect(increment)
for widget in (tasks, run, counter, add):
    layout.addWidget(widget)

window.show()
QtAsyncio.run()
