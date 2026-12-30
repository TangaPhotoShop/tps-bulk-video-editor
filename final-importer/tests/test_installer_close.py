import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from tps_backup.installer_close import CLOSED, BUSY, close_if_idle


class InstallerCloseTests(unittest.TestCase):
    def app(self, **changes):
        result = SimpleNamespace(backup_in_progress=False, dropbox_thread=None,
            reference_sync_busy=False, update_busy=False, update_applying=False,
            closing=False, grab_current=lambda: None, destroy=Mock())
        result.__dict__.update(changes)
        return result

    def test_idle_app_exits_without_exit_confirmation(self):
        app = self.app()
        self.assertEqual(close_if_idle(app), CLOSED)
        app.destroy.assert_called_once(); self.assertTrue(app.closing)

    def test_import_and_upload_are_not_stopped(self):
        for values in [dict(backup_in_progress=True), dict(dropbox_thread=SimpleNamespace(is_alive=lambda: True))]:
            app = self.app(**values)
            self.assertEqual(close_if_idle(app), BUSY)
            app.destroy.assert_not_called(); self.assertFalse(app.closing)

    def test_sync_update_and_modal_dialog_are_not_interrupted(self):
        for values in [dict(reference_sync_busy=True), dict(update_busy=True),
                       dict(update_applying=True), dict(grab_current=lambda: object())]:
            app = self.app(**values)
            self.assertEqual(close_if_idle(app), BUSY)
            app.destroy.assert_not_called()

    def test_other_active_worker_also_blocks_installer_close(self):
        started = threading.Event(); finish = threading.Event()
        def work(): started.set(); finish.wait(5)
        worker = threading.Thread(target=work, name='TPS background test')
        worker.start(); started.wait(2)
        try:
            app = self.app()
            self.assertEqual(close_if_idle(app), BUSY)
            app.destroy.assert_not_called()
        finally:
            finish.set(); worker.join(2)


if __name__ == '__main__': unittest.main()
