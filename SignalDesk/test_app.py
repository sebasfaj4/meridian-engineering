import unittest,sqlite3
from app import *
class Tests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.executescript(SCHEMA)
    def act(self,a):
        with self.db:
            return process(self.db,a)
    def test_chain(self):
        self.assertEqual(sum(map(bool,diagnose(['DNS']).values())),5)
    def test_dual(self):
        self.act('Fail DNS')
        self.assertEqual(self.act('Fail Database')['causes']['Portal'],['DNS','Database'])
        self.assertEqual(self.act('Recover DNS')['causes']['Portal'],['Database'])
    def test_repeat(self):
        self.act('Fail DNS')
        self.assertEqual(len(self.act('Fail DNS')['tickets']),1)
    def test_load(self):
        self.act('Fail DNS')
        self.assertEqual(self.act('Fail Gateway')['tickets'][0][3],'Sam')
    def test_sla(self):
        self.act('Fail DNS')
        self.act('Advance 20')
        self.assertEqual(self.act('Recover DNS')['tickets'][0][-1],'Breached')
    def test_met(self):
        self.act('Fail Portal')
        self.act('Recover Portal')
        self.assertEqual(self.act('Advance 20')['tickets'][0][-1],'Met')
    def test_invalid(self):
        self.assertRaises(ValueError,self.act,'Fail X')
    def test_reset(self):
        self.act('Fail API')
        self.assertEqual(self.act('Reset')['tickets'],[])
