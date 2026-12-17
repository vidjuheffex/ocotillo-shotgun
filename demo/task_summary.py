from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QPlainTextEdit, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
run = QPushButton("Count tasks by project and status")
report = QPlainTextEdit()
report.setReadOnly(True)


def total(group):
    """Show a group and its count."""
    return f"{group['group_name']} · {group['summaries']['id']}"


def summarize():
    """Read totals and both levels of groups in one request."""
    result = sg.summarize(
        "Task", [], [{"field": "id", "type": "count"}],
        grouping=[
            {"field": field, "type": "exact", "direction": "asc"}
            for field in ("project", "sg_status_list")
        ],
    )
    lines = [f"All tasks · {result['summaries']['id']}"]
    for project in result.get("groups", []):
        lines.extend(["", total(project)])
        for status in project.get("groups", []):
            lines.append("    " + total(status))
    report.setPlainText("\n".join(lines))


run.clicked.connect(summarize)
layout.addWidget(run)
layout.addWidget(report)
window.show()
app.exec()
