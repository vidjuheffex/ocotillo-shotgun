from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
inspect = QPushButton("Inspect Task fields")
table = QTableWidget(0, 3)
table.setHorizontalHeaderLabels(["Label", "Field", "Type"])
table.setEditTriggers(QTableWidget.NoEditTriggers)


def inspect_fields():
    """Read labels and types from the schema descriptors."""
    fields = sg.schema_field_read("Task")
    table.setRowCount(len(fields))
    for row, (name, field) in enumerate(fields.items()):
        values = (field["name"]["value"], name,
                  field["data_type"]["value"])
        for col, value in enumerate(values):
            table.setItem(row, col, QTableWidgetItem(value))


inspect.clicked.connect(inspect_fields)
layout.addWidget(inspect)
layout.addWidget(table)
window.show()
app.exec()
