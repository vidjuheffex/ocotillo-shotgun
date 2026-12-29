import asyncio

from PySide6 import QtAsyncio
from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLabel, QPlainTextEdit, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
status = QLabel()
run = QPushButton("Count tasks by project and status")
report = QPlainTextEdit()
report.setReadOnly(True)


def total(group):
    """Show a group and its count."""
    return f"{group['group_name']} · {group['summaries']['id']}"


async def summarize():
    """Read totals and both levels of groups in one request."""
    if not run.isEnabled():
        return
    run.setEnabled(False)
    status.setText("Loading…")
    try:
        result = await asyncio.to_thread(
            sg.summarize, "Task", [], [{"field": "id", "type": "count"}],
            grouping=[
                {"field": field, "type": "exact", "direction": "asc"}
                for field in ("project", "sg_status_list")
            ],
        )
        lines = [f"All tasks · {result['summaries']['id']}"]
        for project in result.get("groups", []):
            lines.extend(["", total(project)])
            for subgroup in project.get("groups", []):
                lines.append("    " + total(subgroup))
        report.setPlainText("\n".join(lines))
    except Exception:
        status.setText("Request failed. Try again.")
    else:
        status.clear()
    finally:
        run.setEnabled(True)


run.clicked.connect(lambda: asyncio.create_task(summarize()))
layout.addWidget(run)
layout.addWidget(report)
layout.addWidget(status)
window.show()
QtAsyncio.run()
