from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLabel, QPlainTextEdit, QPushButton, QSpinBox,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
note_id = QSpinBox()
note_id.setRange(1, 2147483647)
note_id.setValue(123)
read = QPushButton("Read thread")
discussion = QPlainTextEdit()
discussion.setReadOnly(True)


def entry_text(entry):
    """Format the three kinds of thread entry."""
    if entry["type"] == "Note":
        return f"{entry['subject']}\n{entry['content']}"
    if entry["type"] == "Reply":
        author = (entry["user"] or {}).get("name") or "Reply"
        return f"{author}\n{entry['content']}"
    return f"Attachment · {entry['filename']}"


def read_thread():
    """Request extra fields by entity type."""
    thread = sg.note_thread_read(
        note_id.value(),
        entity_fields={"Note": ["subject"], "Attachment": ["filename"]},
    )
    discussion.setPlainText("\n\n".join(map(entry_text, thread)))


read.clicked.connect(read_thread)
for widget in (QLabel("Note ID"), note_id, read, discussion):
    layout.addWidget(widget)
window.show()
app.exec()
