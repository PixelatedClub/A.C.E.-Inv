"""Read-only daily series from retained inventory and cadet records."""
from collections import defaultdict
from contextlib import closing
from datetime import date, timedelta

from .cic_questions import question_for

FAMILIES = ('OCP', 'Blues', 'PTG', 'Service dress', 'Other')
METRICS = ('Recorded stock changes', 'Checkouts recorded', 'Returns recorded',
           'Cadet profiles', 'Fitting entries', 'CIC approvals', 'Catalog additions')


def inventory_history(service):
    events = {metric: defaultdict(lambda: defaultdict(int)) for metric in METRICS}
    skipped = 0
    def family(row):
        item = dict(row)
        item['subcategory'] = item.get('item_type','')
        prefix = question_for(item).split('.')[0]
        return {'ocp':'OCP','blues':'Blues','ptg':'PTG','service':'Service dress'}.get(prefix,'Other')
    def add(metric, stamp, amount=1, group='Other'):
        nonlocal skipped
        try:
            day = date.fromisoformat(str(stamp or '')[:10])
        except ValueError:
            skipped += 1
            return
        events[metric][day][group] += amount
    with closing(service.database.connect()) as connection:
        connection.execute('BEGIN')
        current_units = connection.execute('SELECT coalesce(sum(total_quantity),0) FROM items').fetchone()[0]
        for row in connection.execute('SELECT * FROM inventory_changes'):
            add(METRICS[0],row['event_time'],row['quantity_change'],family(row))
            if row['action'] in ('New Item Added','New Item Added (Recovered)',
                                 'New Item Added (Recovered from Backup)',
                                 'Catalog Baseline Created','Catalog Item Added'):
                add(METRICS[6],row['event_time'],group=family(row))
        for row in connection.execute('''SELECT t.checkout_time,t.return_time,t.disposition,
                i.item_name,i.category,i.item_type FROM transactions t JOIN items i USING(barcode_id)'''):
            group = family(row)
            add(METRICS[1],row['checkout_time'],group=group)
            if row['return_time'] and row['disposition']=='Returned':
                add(METRICS[2],row['return_time'],group=group)
        for row in connection.execute('SELECT created_at FROM cadets'):
            add(METRICS[3],row['created_at'],group='Cadets')
        for row in connection.execute('SELECT created_at FROM cadet_size_entries'):
            add(METRICS[4],row['created_at'],group='Fittings')
        for row in connection.execute("SELECT approved_at FROM cic_cards WHERE status='Approved'"):
            add(METRICS[5],row['approved_at'],group='Approved cards')
    recorded = [day for metric in events.values() for day in metric]
    start = min(recorded, default=date.today())
    end = max([date.today(),*recorded])
    days = [start+timedelta(days=index) for index in range((end-start).days+1)]
    series = {}
    for metric, daily in events.items():
        groups = sorted({group for counts in daily.values() for group in counts})
        totals = dict.fromkeys(groups,0)
        rows = []
        for day in days:
            for group, value in daily.get(day,{}).items():
                totals[group] += value
            rows.append(dict(totals))
        series[metric] = rows
    return {'dates':[day.isoformat() for day in days], 'series':series,
            'current_units':current_units, 'skipped_dates':skipped}
