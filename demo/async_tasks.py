import os

from dotenv import load_dotenv
from PySide6.QtCore import QThreadPool, QTimer
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton, QVBoxLayout, QWidget,
)
from shotgun_api3 import Shotgun

load_dotenv()
sg = Shotgun(
    os.environ["SHOTGUN_URL"],
    script_name=os.environ["SHOTGUN_SCRIPT_NAME"],
    api_key=os.environ["SHOTGUN_SCRIPT_API_KEY"],
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
run = QPushButton("Run query")
tasks = QLabel("0")
add = QPushButton("Add one")
clicks = QLabel("0")


def run_query():
    """Start the request without blocking Qt."""
    run.setEnabled(False)
    QThreadPool.globalInstance().start(fetch_tasks)


def fetch_tasks():
    """Query on a worker and send the count back to Qt."""
    try:
        result = sg.find("Task", [], ["id"], limit=20)
        count = str(len(result))
    except Exception:
        count = "Query failed"
    QTimer.singleShot(0, window, lambda: show_count(count))


def show_count(count):
    """Update the widgets on the UI thread."""
    tasks.setText(count)
    run.setEnabled(True)


def increment():
    """Handle clicks even while the query runs."""
    clicks.setText(str(int(clicks.text()) + 1))


run.clicked.connect(run_query)
add.clicked.connect(increment)
for widget in (QLabel("Tasks returned"), run, tasks,
               QLabel("Clicks"), add, clicks):
    layout.addWidget(widget)

window.show()
app.exec()
