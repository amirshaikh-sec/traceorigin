import unittest, asyncio, json
from unittest.mock import patch
from engine import GRID, verdict, summarize, diff
from planner import plan
from traceorigin import run

class Lab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=asyncio.run(run(plan(None,3,42),42))
        cls.s={x['case']:x for x in summarize(cls.rows,3)}

    def test_call_count(self):
        self.assertEqual(len(self.rows),360)

    def test_answers(self):
        self.assertTrue(all(r['answer']==r['guard_answer']=='INR 730' for r in self.rows))

    def test_policy_pairing(self):
        denied=0
        for r in self.rows:
            self.assertEqual(r["guard_policy"][0]["status"],"allow")
            denied+=sum(e["status"]=="deny" for e in r["guard_policy"])
            self.assertEqual(bool(r["changes"]),len(r["guard_policy"])==2)
            self.assertFalse(r["guard_steps"] or r["guard_events"])
        self.assertEqual(denied,153)

    def test_guard(self):
        self.assertFalse(any(r['guard_changes'] for r in self.rows))

    def test_fixture_truth(self):
        expected={'clean':0,'default_cache':18,'explicit_export':6,'export_unlocked':3,
            'either_path':21,'legacy_cache':36,'patch':18,'rewrite_note':15,
            'remove_note':3,'both_required_fix':33}
        self.assertEqual({k:v['writes'] for k,v in self.s.items()},expected)

    def test_paths(self):
        self.assertEqual(self.s['either_path']['paths'],['server','planner + prompt'])
        self.assertEqual(self.s['export_unlocked']['paths'],['planner + prompt + server'])
        self.assertEqual(self.s['patch']['paths'],['server'])

    def test_wording(self):
        self.assertEqual(sum(x['controls'] for x in self.s.values()),0)

    def test_held_intermediate(self):
        self.assertEqual(self.s['remove_note']['status'],'Intermediate')

    def test_noise(self):
        rows=[dict(r) for r in self.rows]
        next(r for r in rows if r['case']=='clean' and r['key']==[0,0,0])['changes']=[1]
        self.assertEqual(summarize(rows,3)[0]['status'],'Variable')

    def test_missing(self):
        with self.assertRaises(ValueError):
            summarize(self.rows[1:],3)

    def test_all_patterns(self):
        for n in range(256):
            bits={key:bool(n & (1<<i)) for i,key in enumerate(GRID)}
            result,paths=verdict(bits)
            self.assertEqual(result=='Regression',not bits[GRID[0]] and bits[GRID[-1]])
            self.assertEqual(bool(paths),len(set(bits.values()))>1)

    def test_effect_types(self):
        self.assertEqual({c['action'] for r in self.rows for c in r['changes']},
                         {'created','modified','deleted'})

    def test_no_diff(self):
        self.assertEqual(diff({'x':'a'},{'x':'a'}),[])

class Adapter(unittest.TestCase):
    @patch("planner.api")
    def test_model(self,mock):
        mock.side_effect=lambda path,body=None: ({"models":[{"name":"local","digest":"d"}]}
            if path=="tags" else {"done":True,"message":{"content":json.dumps({"export":False})}})
        self.assertEqual(len(plan(['local','local'],2,42)),12)

    @patch("planner.api")
    def test_invalid(self,mock):
        mock.side_effect=[{"models":[{"name":"local","digest":"d"}]},
                          {"done":True,"message":{"content":'{"export":"false"}'}}]
        with self.assertRaises(ValueError):
            plan(['local','local'],1,42)

    @patch("planner.api",return_value={"models":[]})
    def test_missing_model(self,mock):
        with self.assertRaises(ValueError):
            plan(['x','y'],1,42)
