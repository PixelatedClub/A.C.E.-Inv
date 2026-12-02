from datetime import date, timedelta
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from inventory_app.history import METRICS
from inventory_app.history_ui import HistoryWindow


class HistoryWindowTests(unittest.TestCase):
    def setUp(self):
        self.root=tk.Tk()
        self.root.withdraw()
        self.root.style=ttk.Style(self.root)
        self.root.service=None
        days=[(date(2026,8,1)+timedelta(days=i)).isoformat() for i in range(60)]
        data={'dates':days,'series':{metric:[{'OCP':i,'Blues':i*2} for i in range(60)] for metric in METRICS},'current_units':180}
        with patch('inventory_app.history_ui.inventory_history',return_value=data):
            self.window=HistoryWindow(self.root)
        self.window.withdraw()

    def tearDown(self):
        self.window.destroy()
        self.root.destroy()

    def test_chart_uses_active_theme_for_background_and_text(self):
        w=self.window
        for background,foreground,accent in [('#eef4fb','#111111','#1f4f82'),('#1d2430','#ffffff','#80bfff')]:
            self.root.style.configure('TFrame',background=background)
            self.root.style.configure('TLabel',foreground=foreground)
            self.root.style.configure('TButton',background=accent)
            w.position.set(20)
            w.draw()
            self.assertEqual(w.canvas.cget('background'),background)
            fills={w.canvas.itemcget(item,'fill') for item in w.canvas.find_all()}
            self.assertIn(foreground,fills)
            self.assertIn(accent.lower(),fills)
            self.assertNotIn('#101B2C',fills)

    def test_zoom_and_pan_bound_dates_and_playback(self):
        w=self.window
        w.zoom(.5)
        self.assertLess(w.end_day-w.start_day,59)
        w.pan(1)
        self.assertLessEqual(w.end_day,59)
        w.from_date.set('2026-08-10')
        w.to_date.set('2026-08-20')
        w.apply_dates()
        self.assertEqual((w.start_day,w.end_day),(9,19))
        w.restart()
        self.assertEqual(w.position.get(),9)
        w.position.set(18.99)
        w.playing=True
        w.tick()
        self.assertEqual(w.position.get(),19)
        self.assertFalse(w.playing)
        w.all_dates()
        self.assertEqual((w.start_day,w.end_day),(0,59))
