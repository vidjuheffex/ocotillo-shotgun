from demo_client import sg, initial_task
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
create = QPushButton("Create task")
summary = QLabel("No task yet")
retire = QPushButton("Retire")
revive = QPushButton("Revive")
retire.setEnabled(False)
revive.setEnabled(False)


def show_task(retired):
    """Keep the returned fields while the record is retired."""
    status = "Retired" if retired else task["sg_status_list"]
    summary.setText(f"{task['content']} · Task #{task['id']} · {status}")
    retire.setEnabled(not retired)
    revive.setEnabled(retired)


def create_task():
    """Request the title and status with the new Task."""
    global task
    task = sg.create(
        "Task",
        {"project": initial_task["project"],
         "entity": initial_task["entity"],
         "content": "Color review"},
        return_fields=["content", "sg_status_list"],
    )
    create.setEnabled(False)
    show_task(False)


create.clicked.connect(create_task)
retire.clicked.connect(lambda: show_task(sg.delete("Task", task["id"])))
revive.clicked.connect(lambda: show_task(not sg.revive("Task", task["id"])))
for widget in (create, summary, retire, revive):
    layout.addWidget(widget)
window.show()
app.exec()
