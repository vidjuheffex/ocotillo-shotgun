from demo_client import sg, initial_task
from PySide6.QtWidgets import (
    QApplication, QComboBox, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

task = initial_task

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
saved = QLabel(f"Saved status · {task['sg_status_list']}")
status = QComboBox()
status.addItem("In progress", "ip")
status.addItem("In review", "rev")
status.addItem("Final", "fin")
status.setCurrentIndex(status.findData(task["sg_status_list"]))
save = QPushButton("Save status")


def save_status():
    """Replace the Task with the one returned by update."""
    global task
    task = sg.update(
        task["type"], task["id"],
        {"sg_status_list": status.currentData()},
    )
    saved.setText(f"Saved status · {task['sg_status_list']}")


layout.addWidget(QLabel(task["content"]))
layout.addWidget(saved)
layout.addWidget(status)
layout.addWidget(save)
save.clicked.connect(save_status)
window.show()
app.exec()
