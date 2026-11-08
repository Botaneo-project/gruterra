import ast
import sys
import unittest
from datetime import datetime,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from i18n import traduire_courant as t, utiliser_langue


def function():
    p=Path(__file__).resolve().parents[1]/'_app'/'interface.py'
    tree=ast.parse(p.read_text(encoding='utf-8'))
    node=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='_resume_reperes_post_arrosage')
    env={'t':t,'timedelta':timedelta}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'fixture','exec'),env)
    return env['_resume_reperes_post_arrosage']


class MarkerTests(unittest.TestCase):
    def test_only_post_session_points_used_and_each_time_used_once(self):
        end=datetime(2026,10,20,22,18)
        points=[(end-timedelta(minutes=2),44),(end+timedelta(minutes=10),16),
                (end+timedelta(minutes=30),18),(end+timedelta(minutes=60),19)]
        with utiliser_langue('fr'):
            result=function()(points,end,(end-timedelta(minutes=30),15))
        self.assertIn('10 min : 16 % (20/10 22:28)',result)
        self.assertIn('30 min : 18 % (20/10 22:48)',result)
        self.assertIn('1 h : 19 % (20/10 23:18)',result)
        self.assertNotIn('44 %',result)

    def test_duplicate_and_conflicting_values_not_used_twice(self):
        end=datetime(2026,10,20,22,18)
        at=end+timedelta(minutes=30)
        with utiliser_langue('fr'):
            result=function()([(at,18),(at,18),(at,19)],end,(end-timedelta(hours=1),16))
        self.assertIn('en attente',result)

    def test_missing_checkpoints_are_not_filled_with_one_reading(self):
        end=datetime(2026,10,20,22,18)
        with utiliser_langue('fr'):
            result=function()([(end+timedelta(minutes=20),18)],end,(end-timedelta(hours=1),16))
        self.assertIn('10 min : —',result)
        self.assertIn('30 min : 18 %',result)
        self.assertIn('1 h : —',result)
