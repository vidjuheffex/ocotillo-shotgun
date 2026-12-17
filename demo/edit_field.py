from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
create = QPushButton("Create field")
summary = QLabel()
rename = QPushButton("Rename field")
delete = QPushButton("Delete field")


def display(label=None):
    """Show the label alongside the internal name."""
    summary.setText(f"{label} · {name}" if label else "No custom field")
    create.setEnabled(label is None)
    rename.setEnabled(label is not None)
    delete.setEnabled(label is not None)


def create_field():
    """Keep the internal name assigned by ShotGrid."""
    global name
    name = sg.schema_field_create("Task", "text", "Department Notes")
    display("Department Notes")


def rename_field():
    """Reload the field after changing its display label."""
    sg.schema_field_update("Task", name, {"name": "Department Feedback"})
    field = sg.schema_field_read("Task", name)[name]
    display(field["name"]["value"])


def delete_field():
    """Remove the custom field."""
    sg.schema_field_delete("Task", name)
    display()


display()
create.clicked.connect(create_field)
rename.clicked.connect(rename_field)
delete.clicked.connect(delete_field)
for widget in (create, summary, rename, delete):
    layout.addWidget(widget)
window.show()
app.exec()
