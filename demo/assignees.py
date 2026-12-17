from demo_client import sg, initial_task
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
task = initial_task
alex = {"type": "HumanUser", "id": 1}
people = QLabel()
add = QPushButton("Add Alex")
remove = QPushButton("Remove Alex")


def show_people():
    """Display all links returned for the field."""
    people.setText(", ".join(
        person["name"] for person in task["task_assignees"]
    ))


def assign(mode):
    """Change one link without replacing the rest of the team."""
    global task
    task = sg.update(
        "Task", task["id"], {"task_assignees": [alex]},
        multi_entity_update_modes={"task_assignees": mode},
    )
    show_people()


show_people()
add.clicked.connect(lambda: assign("add"))
remove.clicked.connect(lambda: assign("remove"))
for widget in (QLabel(initial_task["content"]), people, add, remove):
    layout.addWidget(widget)
window.show()
app.exec()
