"""Real Tk window/button smoke test in Xvfb, with a simulated transport.

The separate backend sync suite exercises actual HTTP and PostgreSQL.
Run: xvfb-run -a python -m unittest desktop.gui_smoke -v
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import os
import time
import tkinter as tk

from .app import App
from .storage import LocalERP
from .tests import FakeAPI


class DesktopGUI(TestCase):
    def test_window_and_offline_workflow(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "terminal.sqlite3"
            api = FakeAPI()
            database = LocalERP(path)
            root = tk.Tk()
            def wait_for_sync(app):
                until = time.monotonic() + 8
                while app.busy and time.monotonic() < until:
                    root.update()
                    time.sleep(.03)
                self.assertFalse(app.busy, "sync thread did not finish")
                root.update()
            def screenshot(name):
                folder = os.environ.get("QA_SCREENSHOTS")
                if folder:
                    from PIL import ImageGrab
                    root.update()
                    target = Path(folder)
                    target.mkdir(parents=True, exist_ok=True)
                    x, y = root.winfo_rootx(), root.winfo_rooty()
                    ImageGrab.grab(bbox=(x, y, x+root.winfo_width(), y+root.winfo_height())).save(target / (name+".png"))
            try:
                app = App(root, database)
                root.update()
                self.assertTrue(root.winfo_viewable())
                self.assertEqual(root.title(), "KI BARATO — ERP Desktop | Demonstração")
                with patch("desktop.app.API", return_value=api), patch("desktop.app.messagebox.showinfo"):
                    app.sync_button.invoke()
                    wait_for_sync(app)
                    self.assertIn("Catálogo atualizado", app.status.get())
                    self.assertEqual(app.products.get_children(), ("1",))
                    app.products.selection_set("1")
                    app.qty.set("2")
                    app.add_button.invoke()
                    root.update()
                    self.assertEqual(app.total.get(), "R$ 24,60")
                    app.received.set("30,00")
                    for button in (app.add_button, app.record_button, app.sync_button):
                        self.assertTrue(button.winfo_viewable())
                        self.assertLessEqual(button.winfo_rootx()+button.winfo_width(), root.winfo_rootx()+root.winfo_width())
                    screenshot("15-desktop-venda")
                    app.record_button.invoke()
                    root.update()
                    self.assertEqual(database.sales()[0]["status"], "pending")
                    self.assertEqual(int(app.products.item("1")["values"][-1]), 3)
                    self.assertEqual(app.total.get(), "R$ 0,00")
            finally:
                root.destroy()

            root = tk.Tk()
            try:
                database = LocalERP(path)
                app = App(root, database)
                root.update()
                self.assertEqual(database.sales()[0]["status"], "pending")
                self.assertEqual(app.history.item(app.history.get_children()[0])["values"][1], "Pendente")
                with patch("desktop.app.API", return_value=api):
                    app.sync_button.invoke()
                    wait_for_sync(app)
                    app.sync_button.invoke()
                    wait_for_sync(app)
                self.assertEqual(len(api.committed), 1)
                self.assertEqual(database.sales()[0]["status"], "synced")
                self.assertEqual(app.history.item(app.history.get_children()[0])["values"][1], "Sincronizada")
                # Show the history tab for the capture.
                app.history.master.master.select(app.history.master)
                root.update()
                screenshot("16-desktop-fila")
                print("TKINTER OK: janela, widgets, venda, reinicio, fila e retry; transporte simulado.")
            finally:
                root.destroy()
