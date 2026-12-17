from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLineEdit, QPlainTextEdit, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
term = QLineEdit("Layout")
search_button = QPushButton("Search assets and in-progress tasks")
results = QPlainTextEdit()
results.setReadOnly(True)


def search():
    """Search both types with a filter specific to Tasks."""
    response = sg.text_search(
        term.text(),
        {"Asset": [], "Task": [["sg_status_list", "is", "ip"]]},
        limit=10,
    )
    lines = [
        f"{record['type']} · {record['name']} · #{record['id']}"
        for record in response["matches"]
    ]
    results.setPlainText("\n".join(lines) or "No matches")


term.textChanged.connect(
    lambda text: search_button.setEnabled(len(text) >= 3)
)
search_button.clicked.connect(search)
for widget in (term, search_button, results):
    layout.addWidget(widget)
window.show()
app.exec()
