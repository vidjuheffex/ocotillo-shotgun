from demo_client import sg
from PySide6.QtWidgets import (
    QApplication, QLabel, QPlainTextEdit, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
upload = QPushButton("Upload review.txt")
url = QLabel("No attachment yet")
download = QPushButton("Download review")
download.setEnabled(False)
review = QPlainTextEdit()
review.setReadOnly(True)


def upload_review():
    """Keep the attachment ID returned by the upload."""
    global attachment
    identifier = sg.upload("Version", 7, "review.txt")
    attachment = {"type": "Attachment", "id": identifier}
    url.setText(sg.get_attachment_download_url(attachment))
    review.clear()
    download.setEnabled(True)


def download_review():
    """Read the text directly from memory."""
    review.setPlainText(sg.download_attachment(attachment).decode("utf-8"))


upload.clicked.connect(upload_review)
download.clicked.connect(download_review)
for widget in (upload, url, download, review):
    layout.addWidget(widget)
window.show()
app.exec()
