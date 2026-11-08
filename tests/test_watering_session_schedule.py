import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import database
import watering_schedule as schedule


class SessionScheduleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'fictional.db'
        p=patch.object(database,'get_connection',side_effect=lambda:sqlite3.connect(self.path));p.start();self.addCleanup(p.stop)
        p=patch.object(database,'_SCHEMA_INITIALISE',False);p.start();self.addCleanup(p.stop)
        database.initialiser_schema();self.plant=database.ajouter_plante('Fixture','Fixture')
        self.addCleanup(schedule.release,self.plant)
        self.start=datetime(2026,11,4,12,0)

    def water(self,when,volume):
        return database.enregistrer_arrosage_plante(self.plant,when.isoformat(),quantite_ml=volume)

    def requests(self):
        with closing(database.get_connection()) as db:
            return db.execute('SELECT id,arrosage_id,raison,statut,date_prevue FROM collectes_prioritaires ORDER BY id').fetchall()

    def test_two_fractions_replan_once_without_reopening_finished_work(self):
        first=self.water(self.start,30);a=schedule.prepare_session_requests(self.plant,first)
        self.assertTrue(schedule.claim(a['immediate'],self.start))
        database.marquer_collecte_prioritaire_tentee(a['immediate'],statut='reussie')
        schedule.release(self.plant)
        self.assertTrue(schedule.claim(a['slots']['post_arrosage_10min'],self.start+timedelta(minutes=10)))
        database.marquer_collecte_prioritaire_tentee(a['slots']['post_arrosage_10min'],statut='reussie')
        schedule.release(self.plant)
        second_time=self.start+timedelta(minutes=12)
        second=self.water(second_time,40);b=schedule.prepare_session_requests(self.plant,second)
        rows=self.requests();byid={x[0]:x for x in rows}
        self.assertEqual(byid[a['immediate']][3],'reussie')
        self.assertEqual(byid[a['slots']['post_arrosage_10min']][3],'reussie')
        self.assertEqual(byid[a['slots']['post_arrosage_30min']][3],'remplacee')
        self.assertFalse(schedule.claim(a['slots']['post_arrosage_30min'],second_time+timedelta(hours=1)))
        for minute in (10,30,60):
            row=byid[b['slots'][f'post_arrosage_{minute}min']]
            self.assertEqual(row[4],(second_time+timedelta(minutes=minute)).isoformat())
        self.assertEqual(len(database.get_arrosages_plante(self.plant)),2)
        self.assertEqual(schedule.prepare_session_requests(self.plant,second)['slots'],b['slots'])
        self.assertEqual(len(self.requests()),len(rows))

    def test_late_requests_do_not_produce_multiple_backdated_readings(self):
        water=self.water(self.start,70);r=schedule.prepare_session_requests(self.plant,water)
        now=self.start+timedelta(minutes=61)
        self.assertFalse(schedule.claim(r['slots']['post_arrosage_10min'],now))
        self.assertFalse(schedule.claim(r['slots']['post_arrosage_30min'],now))
        self.assertTrue(schedule.claim(r['slots']['post_arrosage_60min'],now))
        state={row[2]:row[3] for row in self.requests()}
        self.assertEqual(state['post_arrosage_10min'],'manquee')
        self.assertEqual(state['post_arrosage_30min'],'manquee')

    def test_checkpoint_far_too_late_is_marked_missed(self):
        water=self.water(self.start,70); result=schedule.prepare_session_requests(self.plant,water)
        ident=result['slots']['post_arrosage_60min']
        self.assertFalse(schedule.claim(ident,self.start+timedelta(hours=3)))
        self.assertEqual({row[0]:row[3] for row in self.requests()}[ident],'manquee')

    def test_running_collection_is_not_cancelled_or_duplicated(self):
        first=self.water(self.start,30);a=schedule.prepare_session_requests(self.plant,first)
        self.assertTrue(schedule.claim(a['slots']['post_arrosage_10min'],self.start+timedelta(minutes=10)))
        second=self.water(self.start+timedelta(minutes=12),40);b=schedule.prepare_session_requests(self.plant,second)
        self.assertEqual(b['in_progress'],1)
        self.assertEqual({row[0]:row[3] for row in self.requests()}[a['slots']['post_arrosage_10min']],'en_cours')
        with closing(database.get_connection()) as db,db:
            db.execute('UPDATE collectes_prioritaires SET derniere_tentative=? WHERE id=?',
                       ((self.start+timedelta(minutes=21)).isoformat(),a['slots']['post_arrosage_10min']))
        self.assertFalse(schedule.claim(b['slots']['post_arrosage_10min'],self.start+timedelta(minutes=22)))
        # The operation is still active even after its DB lease appears stale.
        self.assertFalse(schedule.claim(b['slots']['post_arrosage_10min'],self.start+timedelta(minutes=28)))

    def test_old_fraction_cannot_replan_a_newer_session(self):
        first=self.water(self.start,30);schedule.prepare_session_requests(self.plant,first)
        second=self.water(self.start+timedelta(minutes=12),40);schedule.prepare_session_requests(self.plant,second)
        before=self.requests()
        with self.assertRaises(ValueError):schedule.prepare_session_requests(self.plant,first)
        self.assertEqual(self.requests(),before)

    def test_crash_recovery_waits_for_lease_then_can_resume(self):
        water=self.water(self.start,70);r=schedule.prepare_session_requests(self.plant,water)
        ident=r['slots']['post_arrosage_10min']
        self.assertTrue(schedule.claim(ident,self.start+timedelta(minutes=10)))
        schedule.release(self.plant)  # simulate process termination; DB still says en_cours
        self.assertFalse(schedule.claim(ident,self.start+timedelta(minutes=14)))
        self.assertTrue(schedule.claim(ident,self.start+timedelta(minutes=15)))

    def test_latest_fraction_checkpoints_are_visible_without_old_ones(self):
        first=self.water(self.start,30);schedule.prepare_session_requests(self.plant,first)
        second=self.water(self.start+timedelta(minutes=12),40);schedule.prepare_session_requests(self.plant,second)
        rows=schedule.checkpoints_status(self.plant,second)
        self.assertEqual([x[0] for x in rows],['post_arrosage_10min','post_arrosage_30min','post_arrosage_60min'])
        self.assertTrue(all(x[1]=='en_attente' for x in rows))
