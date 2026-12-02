import json
import sqlite3
import unittest

from inventory_app.cic_vocabulary import approved_aliases


class ApprovedVocabularyTests(unittest.TestCase):
    def setUp(self):
        self.connection=sqlite3.connect(':memory:')
        self.connection.row_factory=sqlite3.Row
        self.addCleanup(self.connection.close)
        self.connection.executescript('''
            CREATE TABLE cic_cards(card_id TEXT, cadet_email TEXT, status TEXT);
            CREATE TABLE cic_remote(card_id TEXT, original_json TEXT);
            CREATE TABLE cic_lines(card_id TEXT,group_key TEXT,item_no TEXT,quantity INTEGER);
        ''')
        self.profile={'field_map':{'ocp.coat.sizes':'sizes','ocp.coat.count':'count'}}
        self.catalog={'1':{'group':'ocp.coat','size':'S-R'},'2':{'group':'ocp.coat','size':'S-R'}}

    def example(self, email, phrase, target='1', status='Approved'):
        cid=str(self.connection.execute('select count(*) from cic_cards').fetchone()[0])
        self.connection.execute('insert into cic_cards values(?,?,?)',(cid,email,status))
        self.connection.execute('insert into cic_remote values(?,?)',(cid,json.dumps({'answers':{'sizes':phrase,'count':'1'}})))
        self.connection.execute('insert into cic_lines values(?,?,?,1)',(cid,'ocp.coat',target))

    def test_distinct_cadets_required_and_only_approved_examples_count(self):
        self.example('a@example.invalid','small regular summer')
        self.example('a@example.invalid','small regular summer')
        self.example('b@example.invalid','small regular summer',status='Held')
        self.assertFalse(approved_aliases(self.connection,self.profile,self.catalog))
        self.example('b@example.invalid','small regular summer')
        self.assertEqual(approved_aliases(self.connection,self.profile,self.catalog)['1'],['small regular summer'])

    def test_conflicting_targets_prevent_learning(self):
        for email,target in [('a','1'),('b','1'),('c','2')]:
            self.example(email+'@example.invalid','small regular summer',target)
        self.assertFalse(approved_aliases(self.connection,self.profile,self.catalog))

    def test_missing_weather_and_corrected_sizes_are_not_generalized(self):
        for text in ['small regular','medium regular summer']:
            self.example('a@example.invalid',text)
            self.example('b@example.invalid',text)
        self.assertFalse(approved_aliases(self.connection,self.profile,self.catalog))
