import ast
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import watering_schedule


class ImmediateThread:
    def __init__(self,target,daemon):self.target=target
    def start(self):self.target()


def fixture(sensor):
    path=Path(__file__).resolve().parents[1]/'_app'/'interface.py'
    node=next(n for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='lancer_collecte_prioritaire')
    db=SimpleNamespace(marquer_collecte_prioritaire_tentee=Mock())
    env={'t':lambda key:'{v0} {v1} {v2}', 'root':SimpleNamespace(after=lambda ms,f:f()),
         'obtenir_capteur_plante':Mock(return_value=sensor),'database':db,
         'status_var':SimpleNamespace(set=Mock()),'threading':SimpleNamespace(Thread=ImmediateThread),
         'sync_miflora':SimpleNamespace(synchroniser_capteur_prioritaire_sync=Mock(return_value={'ok':True})),
         'actualiser_interface':Mock()}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'fixture','exec'),env)
    return env,db


class LaunchTests(unittest.TestCase):
    def test_cancelled_request_never_touches_sensor_or_status(self):
        env,db=fixture(None)
        with patch.object(watering_schedule,'claim',return_value=False),patch.object(watering_schedule,'release') as release:
            env['lancer_collecte_prioritaire'](4,demande_id=99)
        env['obtenir_capteur_plante'].assert_not_called();db.marquer_collecte_prioritaire_tentee.assert_not_called();release.assert_not_called()

    def test_missing_sensor_records_state_and_releases_reservation(self):
        env,db=fixture(None)
        with patch.object(watering_schedule,'claim',return_value=True),patch.object(watering_schedule,'release') as release:
            env['lancer_collecte_prioritaire'](4,demande_id=99)
        self.assertEqual(db.marquer_collecte_prioritaire_tentee.call_args.kwargs['statut'],'sans_capteur')
        release.assert_called_once_with(4)

    def test_success_releases_reservation(self):
        env,db=fixture((7,))
        with patch.object(watering_schedule,'claim',return_value=True),patch.object(watering_schedule,'release') as release:
            env['lancer_collecte_prioritaire'](4,demande_id=99)
        self.assertEqual(db.marquer_collecte_prioritaire_tentee.call_args.kwargs['statut'],'reussie')
        release.assert_called_once_with(4)
