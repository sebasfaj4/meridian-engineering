import unittest,sqlite3
from app import *
class Tests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.executescript(SCHEMA)
    def act(self,a):
        with self.db:
            return process(self.db,a)
    def test_dirty(self):
        self.act('Sales')
        self.assertEqual(self.act('Dirty batch')['counts'],{'Accepted':2,'Duplicate':1,
            'Invalid field':1,'Invalid schema':1,'Key conflict':1})
    def test_late(self):
        self.act('Sales')
        self.assertEqual([r[4] for r in self.act('Late arrival')['timeline']],[10000,15000,65000])
    def test_replay(self):
        for a in STEPS[:-1]:
            before=self.act(a)
        self.assertEqual(before,self.act('Replay all'))
    def test_filter(self):
        self.act('Sales')
        self.assertEqual(self.act('Filter Support')['timeline'],[])
    def test_bool(self):
        self.assertEqual(insert(self.db,row('Sales','A',1,True)),'Invalid field')
    def test_import(self):
        with self.db:
            self.assertEqual(process(self.db,'Import',[row('Sales','A',1,42)])['metrics'][0][2],42)
    def test_threshold(self):
        self.assertEqual(self.act('Sales')['metrics'][0][4],1)
    def test_dedup(self):
        self.act('Support')
        self.assertEqual(len(self.act('Support')['timeline']),2)
