from demo_client import sg
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

app = QApplication([])
window = QWidget()
layout = QVBoxLayout(window)
version = {"type": "Version", "id": 7}
shot = {"type": "Shot", "id": 1}
upload = QPushButton("Upload Version thumbnail")
poster = QLabel()
share = QPushButton("Share with Shot")
share.setEnabled(False)
shared = QLabel()
poster.setMinimumHeight(140)
shared.setMinimumHeight(140)


def preview(identifier):
    """Display the returned attachment at a fixed width."""
    pixmap = QPixmap()
    attachment = {"type": "Attachment", "id": identifier}
    pixmap.loadFromData(sg.download_attachment(attachment))
    return pixmap.scaledToWidth(120)


def upload_poster():
    """Upload a thumbnail to the Version."""
    identifier = sg.upload_thumbnail(
        version["type"], version["id"], "../docs/assets/logo.png"
    )
    poster.setPixmap(preview(identifier))
    share.setEnabled(True)


def share_poster():
    """Reuse the Version thumbnail on the Shot."""
    identifier = sg.share_thumbnail([shot], source_entity=version)
    shared.setPixmap(preview(identifier))


upload.clicked.connect(upload_poster)
share.clicked.connect(share_poster)
for widget in (upload, poster, share, shared):
    layout.addWidget(widget)
window.show()
app.exec()
