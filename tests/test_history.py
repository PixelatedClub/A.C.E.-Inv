import gc
from pathlib import Path
import tempfile
import unittest

from inventory_app.config import AppSettings
from inventory_app.services import InventoryService
from inventory_app.history import inventory_history, METRICS


class HistoryTests(unittest.TestCase):
    def test_event_totals_and_returns_exclude_permanent_dispositions(self):
        with tempfile.TemporaryDirectory() as temp:
            service=InventoryService(AppSettings(db_path=str(Path(temp)/'inventory.db')))
            service.create_manual_item(barcode_id='HISTORY-1',item_name='OCP COAT',category='OCP',
                variant='M-R',item_type='All Weather',quantity=4)
            admin={'role':'CADRE','display_name':'CADRE','admin_id':None}
            service.checkout_items_bulk(line_items=[{'barcode_id':'HISTORY-1','quantity':2}],
                cadet_name='Test, Cadet',cadet_email='test@example.invalid',approved_by=admin)
            with service.database.connect() as c:
                ids=[r[0] for r in c.execute('select transaction_id from transactions')]
                c.execute("update transactions set return_time=checkout_time,disposition='Returned' where transaction_id=?",(ids[0],))
                c.execute("update transactions set return_time=checkout_time,disposition='Purchased' where transaction_id=?",(ids[1],))
                expected=c.execute('select sum(quantity_change) from inventory_changes').fetchone()[0]
            c.close()
            result=inventory_history(service)
            self.assertEqual(sum(result['series'][METRICS[0]][-1].values()),expected)
            self.assertEqual(sum(result['series'][METRICS[1]][-1].values()),2)
            self.assertEqual(sum(result['series'][METRICS[2]][-1].values()),1)
            self.assertEqual(sum(result['series'][METRICS[3]][-1].values()),1)
            self.assertEqual(result['current_units'],4)
            self.assertEqual(result['skipped_dates'],0)
            service=None
            gc.collect()
