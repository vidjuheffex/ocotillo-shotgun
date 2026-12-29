"""Exercise the standalone Python comparisons against the same offline data."""

import asyncio
import runpy
import unittest
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication

from demo_client import DemoClient


class ExampleTests(unittest.TestCase):
    """Run the displayed Python files and click the actual controls."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def open_example(self, name, *, local_write=False):
        """Reuse the test event loop and forbid live connections from write examples."""
        connect = Mock(side_effect=AssertionError("Unexpected live connection"))
        client = DemoClient(connect if local_write else None)
        self.addCleanup(connect.assert_not_called)
        with (
            patch("PySide6.QtAsyncio.run"),
            patch("demo_client.sg", client),
            patch.object(self.app, "exec", return_value=0),
            patch("PySide6.QtWidgets.QApplication", return_value=self.app),
        ):
            example = runpy.run_path(f"{name}.py")
        self.addCleanup(example["window"].close)
        return example

    def read(self, button):
        async def click():
            started = asyncio.Event()
            resume = asyncio.Event()
            to_thread = asyncio.to_thread

            # Hold the request open until we observe the busy state, even
            # when the offline client would finish in one event-loop turn.
            async def controlled_read(*args, **kwargs):
                started.set()
                await resume.wait()
                return await to_thread(*args, **kwargs)

            with patch("asyncio.to_thread", controlled_read):
                button.click()
                await started.wait()
                try:
                    self.assertFalse(button.isEnabled())
                finally:
                    resume.set()
                while not button.isEnabled():
                    await asyncio.sleep(0.01)

        with patch("demo_client.sleep"):
            asyncio.run(asyncio.wait_for(click(), 5))

    def test_page_and_preset(self):
        page = self.open_example("task_pages")
        page["page"].setValue(2)
        self.read(page["load"])
        self.assertEqual(page["table"].item(0, 0).text(), "1005")
        page["retired"].click()
        self.read(page["load"])
        self.assertEqual(page["table"].rowCount(), 3)

        versions = self.open_example("latest_versions")
        self.read(versions["recent"])
        self.assertEqual(versions["table"].rowCount(), 6)
        self.read(versions["latest"])
        self.assertEqual(versions["table"].rowCount(), 3)

    def test_failed_search_can_retry(self):
        search = self.open_example("search_records")
        with patch.object(search["sg"], "text_search", side_effect=RuntimeError("offline")):
            self.read(search["search_button"])
        self.assertIn("Request failed", search["status"].text())
        self.read(search["search_button"])
        self.assertEqual(search["status"].text(), "")
        self.assertIn("Layout pass", search["results"].toPlainText())

    def test_search_and_summary(self):
        search = self.open_example("search_records")
        self.read(search["search_button"])
        self.assertIn("Task · Layout pass", search["results"].toPlainText())
        search["term"].setText("Lighting")
        self.read(search["search_button"])
        self.assertEqual(search["results"].toPlainText(), "Asset · Lighting rig · #2")

        summary = self.open_example("task_summary")
        self.read(summary["run"])
        self.assertIn("All tasks · 32", summary["report"].toPlainText())
        self.assertIn("Desert Bloom · 16", summary["report"].toPlainText())

    def test_conversations_and_activity(self):
        thread = self.open_example("note_thread")
        self.read(thread["read"])
        self.assertIn("review-123.png", thread["discussion"].toPlainText())
        events = self.open_example("activity_stream")
        self.read(events["load"])
        self.assertEqual(events["table"].item(0, 1).text(), "Editorial notes")

    def test_schema(self):
        fields = self.open_example("task_fields")
        self.read(fields["inspect"])
        self.assertEqual(fields["table"].item(0, 1).text(), "content")
        edit = self.open_example("edit_field", local_write=True)
        edit["create"].click()
        edit["rename"].click()
        self.assertEqual(edit["summary"].text(), "Department Feedback · sg_department_notes")
        edit["delete"].click()
        self.assertFalse(edit["sg"].custom_fields)

    def test_links_and_lifecycle(self):
        team = self.open_example("assignees", local_write=True)
        team["add"].click()
        self.assertEqual(team["people"].text(), "Sam, Alex")
        team["remove"].click()
        self.assertEqual(team["people"].text(), "Sam")

        task = self.open_example("task_lifecycle", local_write=True)
        task["create"].click()
        task["retire"].click()
        self.assertIn("Retired", task["summary"].text())
        task["revive"].click()
        self.assertIn("Task #2001 · wtg", task["summary"].text())

    def test_files_and_previews(self):
        files = self.open_example("attachments", local_write=True)
        files["upload"].click()
        files["download"].click()
        self.assertIn("Keep the warm rim light.", files["review"].toPlainText())

        previews = self.open_example("thumbnails", local_write=True)
        previews["upload"].click()
        previews["share"].click()
        self.assertEqual(previews["shared"].pixmap().width(), 120)
        self.assertEqual(previews["poster"].pixmap().toImage(), previews["shared"].pixmap().toImage())
        self.assertEqual(len(previews["sg"].files), 1)


if __name__ == "__main__":
    unittest.main()
