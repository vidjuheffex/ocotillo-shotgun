from demo_client import sg, initial_task, obsolete_task
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton, QVBoxLayout, QWidget,
)

requests = [
    {
        "request_type": "create",
        "entity_type": "Task",
        "data": {
            "project": initial_task["project"],
            "entity": initial_task["entity"],
            "content": "Lighting",
        },
    },
    {
        "request_type": "update",
        "entity_type": initial_task["type"],
        "entity_id": initial_task["id"],
        "data": {"sg_status_list": "fin"},
    },
    {
        "request_type": "delete",
        "entity_type": obsolete_task["type"],
        "entity_id": obsolete_task["id"],
    },
]

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
summary = QLabel(
    f"Create Lighting\nMark {initial_task['content']} final"
    f"\nDelete {obsolete_task['content']}"
)
run = QPushButton("Run batch")


def run_batch():
    """Show each result in request order."""
    created, updated, deleted = sg.batch(requests)
    summary.setText(
        f"Created Lighting · Task #{created['id']}"
        f"\n{initial_task['content']} · {updated['sg_status_list']}"
        f"\n{obsolete_task['content']} · {'Deleted' if deleted else 'Kept'}"
    )
    run.setEnabled(False)


layout.addWidget(summary)
layout.addWidget(run)
run.clicked.connect(run_batch)
window.show()
app.exec()
