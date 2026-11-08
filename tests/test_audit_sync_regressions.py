import ast
import asyncio
from datetime import datetime,timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import sync_miflora as sync
import raspberry_sync as raspberry


class GroupedSynchronizationTests(unittest.TestCase):
    def setUp(self):
        self.sensors=[(i,'Sensor '+str(i),'AA:BB:CC:DD:EE:'+str(i).zfill(2),i,None,None,None,None,1,None) for i in (1,2,3)]

    def exercise(self,function,received):
        response={'ok':False,'message':'fixture','collecteur':'raspberry','fresh_sensor_ids':received,
                  'history_pending':True,'fresh_measurement_confirmed':False,'collection_pending':True,'collect_accepted':True,'current_added':2}
        with patch.object(sync.database,'get_capteurs',return_value=self.sensors),patch.object(sync.raspberry_sync,'owned',return_value=True),patch.object(sync,'importer_historique_capteur',new=AsyncMock(return_value={'ok':True,'message':'fixture'})) as history,patch.object(sync,'synchroniser_capteur_prioritaire',new=AsyncMock(return_value=response)) as acquire,patch.object(sync.asyncio,'sleep',new=AsyncMock()):
            result=asyncio.run(function())
            self.assertEqual(acquire.await_count,1)
            if function==sync.synchroniser_tous_avec_historique:self.assertEqual(history.await_count,1)
        return result

    def test_one_read_for_all_with_per_sensor_result(self):
        result=self.exercise(sync.synchroniser_tous_avec_historique,[self.sensors[0][2],self.sensors[2][2]])
        self.assertEqual([r['ok'] for r in result['resultats']],[True,False,True])
        self.assertTrue(all(r['history_pending'] for r in result['resultats']))
        self.assertEqual(sum(r['raspberry_current_added'] for r in result['resultats']),2)

    def test_one_read_in_simple_sync(self):
        result=self.exercise(sync.synchroniser_tous,[self.sensors[0][2]])
        self.assertEqual([r['ok'] for r in result['resultats']],[True,False,False])

    def test_pending_history_triggers_followup_even_when_fresh(self):
        tree=ast.parse((Path(__file__).resolve().parents[1]/'_app/interface.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='controle_raspberry_a_programmer')
        env={};exec(compile(ast.Module(body=[node],type_ignores=[]),'fixture','exec'),env)
        self.assertTrue(env['controle_raspberry_a_programmer']({'resultats':[{'history_pending':True,'fresh_measurement_confirmed':True}]}))
        self.assertFalse(env['controle_raspberry_a_programmer']({'resultats':[{'history_pending':False,'fresh_measurement_confirmed':True}]}))


class DrainTests(unittest.TestCase):
    def test_new_cycle_resets_completion_drain(self):
        now=datetime.now(timezone.utc).isoformat()
        run={'sensor_id':'A','status':'complete','started_at':now,'finished_at':now}
        def batch(status,rows):
            data=[{'kind':'current','sensor_id':'A','time_quality':'ntp','measured_at':now}] if rows else []
            return {'pending':len(data),'rows':data,'collection':{'running':status=='running','history':[run]}}
        queue=[batch('done',True),batch('running',False),batch('done',False),batch('done',False)]
        calls=[]
        def sender(config,op,request=None):
            calls.append(op)
            return {'accepted':True,'status':'pending','message':'fixture'} if op=='collect_now' else queue.pop(0)
        with patch.object(raspberry,'import_batch',return_value=({}, {'rows':[]})),patch.object(raspberry.time,'sleep'),patch.object(raspberry.time,'monotonic',return_value=0):
            result=raspberry.synchronize({'enabled':True,'sensors':['A']},sender,'fixture.db',True)
        self.assertTrue(result['history_complete'])
        self.assertEqual(calls.count('export'),4)

    def test_passive_followup_reports_collector_still_running(self):
        batch={'pending':0,'rows':[],'collection':{'running':True,'history':[]}}
        with patch.object(raspberry,'import_batch',return_value=({}, {'rows':[]})),patch.object(raspberry.time,'sleep'),patch.object(raspberry.time,'monotonic',side_effect=[0,121]):
            result=raspberry.synchronize({'enabled':True,'sensors':['A']},lambda *args:batch,'fixture.db',False)
        self.assertTrue(result['history_pending'])


if __name__=='__main__':unittest.main()
