import gc
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from inventory_app.config import AppSettings
from inventory_app.services import InventoryService, InventoryError

ADMIN = {'admin_id': None, 'display_name': 'CADRE', 'role': 'CADRE'}


class ItemHolderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.service = InventoryService(AppSettings(db_path=str(Path(self.temp.name)/'inventory.db'),backup_interval_ops=10000))
        self.item = self.service.save_generated_barcode(category='Test',item_type='Blouse',item_name='Test OCP Blouse',variant='M R',units_per_barcode=12)

    def tearDown(self):
        self.service = None
        gc.collect()
        self.temp.cleanup()

    def issue(self, name, quantity, due=''):
        return self.service.checkout_items_bulk(line_items=[{'barcode_id':self.item['barcode_id'],'quantity':quantity}],cadet_name=f'{name}, Test',cadet_email=f'{name.lower()}@example.edu',approved_by=ADMIN,loan_due_date=due,loan_purpose='Test loan' if due else '')

    def state(self):
        with self.service.database.connect() as connection:
            return '\n'.join(connection.iterdump())

    def test_current_holders_group_units_exclude_returns_and_acquisitions(self):
        self.issue('Alpha',2)
        due=str(date.today()+timedelta(days=14))
        self.issue('Alpha',2,due)
        self.issue('Beta',2)
        with self.service.database.connect() as connection:
            rows=[dict(r) for r in connection.execute('SELECT * FROM transactions ORDER BY transaction_id')]
        self.service.return_cadet_items(cadet_id=rows[0]['cadet_id'],transaction_ids=[rows[0]['transaction_id']],approved_by=ADMIN)
        self.service.acquire_checked_out_items(cadet_id=rows[-1]['cadet_id'],transaction_ids=[rows[-1]['transaction_id']],disposition='Acquired / Permanent Issue',approved_by=ADMIN)
        before=self.state()
        result=self.service.get_item_holders(self.item['barcode_id'])
        self.assertEqual(result['units_held'],4)
        self.assertEqual(len(result['holders']),2)
        alpha,beta=result['holders']
        self.assertEqual((alpha['quantity'],alpha['checkout_units'],alpha['loan_units'],alpha['loan_due_date']),(3,1,2,due))
        self.assertEqual((beta['quantity'],beta['checkout_units'],beta['loan_units']),(1,1,0))
        self.assertEqual(before,self.state())

    def test_alias_and_renamed_cadet_use_current_profile(self):
        self.issue('Alpha',1)
        first=self.service.get_item_holders(self.item['barcode_id'])['holders'][0]
        self.service.update_cadet(cadet_id=first['cadet_id'],cadet_name='Renamed, Test',cadet_email='renamed@example.edu')
        with self.service.database.connect() as connection:
            connection.execute("INSERT INTO barcode_aliases VALUES(?, ?, datetime('now'), 'Test merge')",('OLD-HOLDER',self.item['barcode_id']))
        result=self.service.get_item_holders('old-holder')
        self.assertEqual(result['item']['barcode_id'],self.item['barcode_id'])
        self.assertEqual(result['holders'][0]['cadet_name'],'Renamed, Test')
        self.assertEqual(result['holders'][0]['cadet_email'],'renamed@example.edu')

    def test_legacy_holder_without_saved_profile_and_empty_item(self):
        self.assertEqual(self.service.get_item_holders(self.item['barcode_id'])['holders'],[])
        self.issue('Legacy',2)
        with self.service.database.connect() as connection:
            connection.execute('UPDATE transactions SET cadet_id=NULL WHERE barcode_id=?',(self.item['barcode_id'],))
        holder=self.service.get_item_holders(self.item['barcode_id'])['holders'][0]
        self.assertIsNone(holder['cadet_id'])
        self.assertEqual(holder['quantity'],2)
        self.assertEqual(holder['cadet_name'],'Legacy, Test')
        with self.assertRaises(InventoryError):
            self.service.get_item_holders('NO-SUCH-BARCODE')

    def test_holders_window_search_and_open_profile(self):
        import tkinter as tk
        from tkinter import ttk
        from types import SimpleNamespace
        from inventory_app.items_ui import show_item_holders
        self.issue('Alpha',1)
        self.issue('Beta',1)
        root=tk.Tk()
        root.withdraw()
        try:
            root.service=self.service
            root.items_tree=ttk.Treeview(root)
            root.items_tree.insert('', 'end',iid=self.item['barcode_id'])
            root.items_tree.selection_set(self.item['barcode_id'])
            root._create_tree=lambda frame,columns,**kw:ttk.Treeview(frame,columns=columns,show='headings',**kw)
            def populate(tree,columns,rows):
                tree.delete(*tree.get_children())
                for row in rows: tree.insert('', 'end',values=[row[c] for c in columns])
            root._populate_tree=populate
            root._show_error=lambda message:self.fail(message)
            root.cadet_search_var=tk.StringVar(root,value='old filter')
            opened=[]
            root.refresh_cadets=lambda:None
            root._load_cadet_details=opened.append
            root.cadets_tab=object()
            root.notebook=SimpleNamespace(select=lambda tab:None)
            show_item_holders(root)
            window=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
            def descendants(widget):
                return [child for w in widget.winfo_children() for child in [w,*descendants(w)]]
            widgets=descendants(window)
            entry=next(w for w in widgets if isinstance(w,ttk.Entry))
            tree=next(w for w in widgets if isinstance(w,ttk.Treeview))
            self.assertEqual(len(tree.get_children()),2)
            entry.insert(0,'BETA@EXAMPLE')
            self.assertEqual(len(tree.get_children()),1)
            self.assertIn('Beta',tree.item(tree.get_children()[0],'values')[0])
            self.assertIsNone(root.grab_current())
            tree.selection_set(tree.get_children()[0])
            next(w for w in widgets if isinstance(w,ttk.Button) and w.cget('text')=='Open Cadet Profile').invoke()
            self.assertEqual(len(opened),1)
            self.assertEqual(root.cadet_search_var.get(),'')
        finally:
            root.destroy()
