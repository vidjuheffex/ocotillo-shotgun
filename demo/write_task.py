from PySide6.QtWidgets import (
    QApplication, QComboBox, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)


class SampleShotgun:
    """Simulate the SDK response without a connection."""

    def update(self, kind, task_id, fields):
        """Return a new record with the updated fields."""
        return {"type": kind, "id": task_id, **fields}


sg = SampleShotgun()
task = {"type": "Task", "id": 1029, "sg_status_list": "ip"}

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
saved = QLabel()
status = QComboBox()
status.addItem("In progress", "ip")
status.addItem("In review", "rev")
status.addItem("Final", "fin")
save = QPushButton("Save status")


def refresh():
    """Show the saved status and allow pending changes."""
    saved.setText(f"Saved status · {task['sg_status_list']}")
    save.setEnabled(status.currentData() != task["sg_status_list"])


def save_status():
    """Replace the Task with the one returned by update."""
    global task
    task = sg.update(
        task["type"], task["id"],
        {"sg_status_list": status.currentData()},
    )
    refresh()


layout.addWidget(QLabel("Task #1029 · Matchmove"))
layout.addWidget(saved)
layout.addWidget(status)
layout.addWidget(save)
status.currentIndexChanged.connect(refresh)
save.clicked.connect(save_status)
refresh()
window.show()
app.exec()
