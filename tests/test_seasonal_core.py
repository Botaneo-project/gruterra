import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import copy
from datetime import datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from seasonal_analysis.reader import readonly,read_plant,SourceError
from seasonal_analysis.core import date_value,describe
from seasonal_analysis.cli import demo_data,main

START=datetime(2026,12,1,tzinfo=timezone.utc)
END=START+timedelta(days=1)


def report(data=None,**kwargs):return describe(data or demo_data(),START,END,END,**kwargs)
def metric(r,name='moisture_pct',segment=0):return r['sensors'][segment]['metrics'][name]


class QualityTests(unittest.TestCase):
    def test_inputs_unchanged_and_json_serializable(self):
        data=demo_data();before=copy.deepcopy(data);r=report(data)
        self.assertEqual(data,before);json.dumps(r,allow_nan=False)

    def test_duplicate_burst_not_independent_evidence(self):
        data=demo_data();data['readings']+=data['readings']*10
        r=report(data)
        self.assertEqual(metric(r)['distinct_instants'],8)
        self.assertEqual(metric(r)['occupied_utc_hours'],8)
        self.assertEqual(metric(r)['diagnostics']['duplicate_rows_collapsed'],80)
        self.assertIsNone(r['reliability']['seasonal_model']['percentage'])

    def test_metric_conflict_does_not_remove_other_variables(self):
        data=demo_data();row=list(data['readings'][-1]);row[0]=100;row[3]=3;data['readings'].append(row)
        r=report(data)
        self.assertEqual(metric(r)['distinct_instants'],7)
        self.assertEqual(metric(r,'temperature_c')['distinct_instants'],8)
        self.assertEqual(r['sensors'][0]['cycles'][0]['return_state'],'insufficient_conflicting_soil')

    def test_zero_is_valid_unless_explicit_light_policy(self):
        data=demo_data();data['readings']=[(1,'2026-12-01T10:00:00Z',-1,0,0,0,None,1)]
        r=report(data)
        self.assertEqual(metric(r)['latest_value'],0)
        self.assertEqual(metric(r,'illuminance_lux')['latest_value'],0)
        data['zero_sensors']={1};r=report(data)
        self.assertEqual(metric(r)['latest_value'],0)
        self.assertEqual(metric(r,'illuminance_lux')['distinct_instants'],0)

    def test_whole_frame_rule_retains_raws(self):
        data=demo_data();data['readings']=[(1,'2026-12-01T10:00:00Z',42,0,136331264,4,None,1)]
        before=copy.deepcopy(data);r=report(data)
        self.assertEqual(data,before)
        self.assertTrue(all(v['distinct_instants']==0 for v in r['sensors'][0]['metrics'].values()))
        self.assertTrue(r['quality_audit'])

    def test_high_but_valid_balcony_light_kept(self):
        data=demo_data();data['readings']=[(1,'2026-12-01T10:00:00Z',21,15,17000,8,None,1)]
        self.assertEqual(metric(report(data),'illuminance_lux')['latest_value'],17000)

    def test_explicit_tests_excluded_before_peer_analysis(self):
        data=demo_data();row=list(data['readings'][0]);row[6]='{"is_test":true}';data['readings']=[row]
        r=report(data);self.assertEqual(r['quality_counts']['metadata_excluded'],1)
        self.assertEqual(metric(r)['distinct_instants'],0)

    def test_invalid_finite_and_range_by_metric(self):
        data=demo_data();data['readings']=[(1,'2026-12-01T10:00:00Z',float('nan'),101,-1,8,None,1),
                                           (2,'2026-12-01T11:00:00Z',True,False,float('inf'),-1,None,1)]
        r=report(data)
        self.assertEqual(metric(r,'conductivity_us_cm')['latest_value'],8)
        self.assertEqual(metric(r,'temperature_c')['distinct_instants'],0)
        self.assertEqual(metric(r)['distinct_instants'],0)

    def test_assignment_boundary_and_unknown_legacy(self):
        data=demo_data();data['boundaries']={1:(1,'2026-12-01T11:00:00Z')}
        self.assertEqual(report(data)['quality_counts']['assignment_excluded'],2)
        data['boundaries']={};r=report(data)
        self.assertEqual(metric(r)['distinct_instants'],8)
        self.assertIn('historical_assignment_unverified',r['warnings'])

    def test_epochs_not_pooled(self):
        data=demo_data();rows=[]
        for i,row in enumerate(data['readings']):
            row=list(row);row[6]=json.dumps({'epoch_id':'a' if i<4 else 'b'});rows.append(row)
        data['readings']=rows;r=report(data)
        self.assertEqual(len(r['sensors']),2)
        self.assertTrue(all(s['metrics']['moisture_pct']['distinct_instants']==4 for s in r['sensors']))
        self.assertTrue(all('sensor_epoch_segments_not_pooled' in s['cycles'][0]['limits'] for s in r['sensors']))

    def test_sensors_not_pooled(self):
        data=demo_data();data['sensors'].append((2,'Second fictitious'))
        data['readings'] += [tuple(list(row[:7])+[2]) for row in data['readings']]
        self.assertEqual(len(report(data)['sensors']),2)

    def test_unknown_provenance_never_called_direct(self):
        data=demo_data();data['readings']=[(1,'2026-12-01T10:00:00Z',21,15,50,8,'00'*16,1)]
        self.assertEqual(report(data)['provenance_counts'],{'unknown':1})

    def test_duplicate_metadata_keys_do_not_hide_exclusion(self):
        data=demo_data();row=list(data['readings'][0]);row[6]='{"quality":"invalid","quality":"ok"}'
        data['readings']=[row];r=report(data)
        self.assertEqual(r['quality_counts']['ambiguous_metadata_excluded'],1)
        self.assertEqual(metric(r)['distinct_instants'],0)

    def test_counter_peer_rule_only_with_known_matching_epoch(self):
        def data_for(epochs):
            data=demo_data();rows=[]
            for i,(soil,epoch) in enumerate(zip((0,15),epochs)):
                raw='01020304'+('00' if i==0 else '01')*12
                meta={'raw_hex':raw}
                if epoch:meta['epoch_id']=epoch
                rows.append((i+1,f'2026-12-01T10:00:{i*30:02d}Z',21,soil,300,8,json.dumps(meta),1))
            data['readings']=rows;return data
        self.assertEqual(metric(report(data_for(('a','a'))))['distinct_instants'],1)
        self.assertEqual(metric(report(data_for((None,None))))['distinct_instants'],2)
        self.assertEqual(len(report(data_for(('a','b')))['sensors']),2)

    def test_half_open_window_and_future(self):
        data=demo_data();data['readings']=[(1,END.isoformat(),21,15,50,8,None,1),(2,(END+timedelta(seconds=1)).isoformat(),21,15,50,8,None,1)]
        r=report(data);self.assertEqual(metric(r)['distinct_instants'],0)
        self.assertEqual(r['quality_counts']['outside_window'],1);self.assertEqual(r['quality_counts']['future_rows'],1)

    def test_no_reliability_percentage_or_air_invented(self):
        r=report()
        self.assertTrue(all(x['percentage'] is None for x in r['reliability'].values()))
        self.assertIsNone(r['environment_context']['relative_humidity'])
        self.assertIsNone(r['calendar_context']['season'])
        self.assertIn('no_watering_recommendation',r['warnings'])


class DateTests(unittest.TestCase):
    def test_local_zone_required(self):
        self.assertEqual(date_value('2026-12-01T12:00:00')[1],'timezone_unknown')
        at,why=date_value('2026-12-01T12:00:00','Europe/Paris');self.assertEqual(at.hour,11)
    def test_dst_fold_and_nonexistent_refused(self):
        for stamp in ('2026-10-25T02:30:00','2026-03-29T02:30:00'):
            self.assertIsNone(date_value(stamp,'Europe/Paris')[0])
    def test_explicit_folds_are_distinct(self):
        a,_=date_value('2026-10-25T02:30:00+02:00');b,_=date_value('2026-10-25T02:30:00+01:00')
        self.assertEqual((b-a).total_seconds(),3600)
    def test_missing_and_invalid(self):
        for stamp in (None, '', 'not-a-date','2026-12-01'):self.assertIsNone(date_value(stamp,'Europe/Paris')[0])
    def test_explicit_period_required(self):
        with self.assertRaises(ValueError):describe(demo_data(),START.replace(tzinfo=None),END,END)
        with self.assertRaises(ValueError):describe(demo_data(),START,END,START)


class CycleTests(unittest.TestCase):
    def test_fractional_session_and_sustained_return(self):
        c=report()['sensors'][0]['cycles'][0]
        self.assertEqual(c['apport_ids'],[1,2]);self.assertEqual(c['volume_ml'],60)
        self.assertEqual(c['baseline']['value'],17)
        self.assertEqual(c['return_state'],'sustained_observed')

    def test_intermediate_apport_peak_is_preserved_and_distinguished(self):
        data=demo_data();data['readings'].append((99,'2026-12-01T09:05:00Z',21,31,300,42,'{"epoch_id":"demo"}',1))
        c=report(data)['sensors'][0]['cycles'][0]
        self.assertEqual(c['during_session_peak']['value'],31)
        self.assertEqual(c['peak']['value'],26)
        self.assertEqual(c['during_session_distinct_instants'],1)
    def test_partial_volume_not_invented(self):
        data=demo_data();row=list(data['waterings'][1]);row[3]=None;data['waterings'][1]=row
        c=report(data)['sensors'][0]['cycles'][0]
        self.assertIsNone(c['volume_ml']);self.assertEqual(c['known_volume_ml'],40);self.assertTrue(c['partial_volume'])

    def test_invalid_volume_is_unknown_not_zero_or_one(self):
        for volume in (True,False,-1,float('nan'),'not-a-volume'):
            data=demo_data();row=list(data['waterings'][1]);row[3]=volume;data['waterings'][1]=row
            c=report(data)['sensors'][0]['cycles'][0]
            self.assertIsNone(c['volume_ml']);self.assertEqual(c['known_volume_ml'],40)
    def test_baseline_never_replaced_by_first_post_watering(self):
        data=demo_data();data['readings']=data['readings'][1:]
        c=report(data)['sensors'][0]['cycles'][0]
        self.assertIsNone(c['baseline']);self.assertEqual(c['return_state'],'insufficient')
    def test_single_low_point_is_not_durable(self):
        data=demo_data();data['readings']=data['readings'][:5]
        self.assertEqual(report(data)['sensors'][0]['cycles'][0]['return_state'],'insufficient_return')
    def test_next_session_does_not_complete_previous_return(self):
        data=demo_data();data['waterings'].append((3,1,'2026-12-01T15:00:00Z',40,None,None,None,None,None,None,None,None))
        c=report(data)['sensors'][0]['cycles'][0]
        self.assertIn('return_not_confirmed_before_next_watering',c['limits'])
        self.assertEqual(c['latest']['value'],19)

    def test_historical_completed_cycle_is_evaluated_at_its_own_cutoff(self):
        data=demo_data();data['waterings'].append((3,1,'2026-12-02T09:00:00Z',40,None,None,None,None,None,None,None,None))
        later=START+timedelta(days=10)
        r=describe(data,START,later,later)
        self.assertEqual(r['sensors'][0]['cycles'][0]['return_state'],'sustained_observed')
    def test_no_long_gap_interpolation(self):
        data=demo_data();data['readings']=[data['readings'][0],data['readings'][1],data['readings'][-1]]
        c=report(data)['sensors'][0]['cycles'][0];self.assertIsNone(c['endpoint_rate_pct_points_per_day'])


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'fictional.sqlite3'
        db=sqlite3.connect(self.path)
        try:
            db.executescript('''CREATE TABLE plantes(id INTEGER,nom TEXT);
                INSERT INTO plantes VALUES(1,'Fictional');
                CREATE TABLE capteurs(id INTEGER,nom TEXT,plante_id INTEGER,actif INTEGER);
                INSERT INTO capteurs VALUES(1,'Fictional sensor',1,1);
                CREATE TABLE mesures(id INTEGER,date_heure TEXT,temperature REAL,humidite REAL,luminosite REAL,conductivite REAL,donnees_brutes TEXT,capteur_id INTEGER);
                INSERT INTO mesures VALUES(1,'2026-12-01T10:00:00Z',21,14,300,8,NULL,1);''')
            db.commit()
        finally:db.close()
    def test_read_only_file_and_directory_unchanged(self):
        before=self.path.read_bytes();files=set(self.path.parent.iterdir())
        data=read_plant(self.path,1);r=report(data)
        self.assertEqual(metric(r)['latest_value'],14)
        self.assertEqual(self.path.read_bytes(),before);self.assertEqual(set(self.path.parent.iterdir()),files)
    def test_writes_ddl_attach_functions_and_pragmas_denied(self):
        statements=['INSERT INTO plantes VALUES(2,\'No\')','CREATE TABLE x(y)','DROP TABLE plantes',
                    'PRAGMA user_version=1',"ATTACH DATABASE ':memory:' AS other","SELECT load_extension('nonexistent')",'VACUUM']
        for sql in statements:
            with readonly(self.path) as db:
                with self.assertRaises(sqlite3.DatabaseError):db.execute(sql)
    def test_missing_path_never_created(self):
        missing=self.path.parent/'absent.sqlite3'
        with self.assertRaises(FileNotFoundError):read_plant(missing,1)
        self.assertFalse(missing.exists())
    def test_optional_tables_absent_no_schema_created(self):
        data=read_plant(self.path,1);self.assertEqual(data['waterings'],[])
        with readonly(self.path) as db:
            tables=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        self.assertEqual(set(tables),{'plantes','capteurs','mesures'})

    def test_existing_zero_policy_applied_without_changing_soil(self):
        db=sqlite3.connect(self.path)
        try:
            db.executescript('CREATE TABLE light_zero_policy_v1(sensor_id INTEGER,enabled INTEGER); INSERT INTO light_zero_policy_v1 VALUES(1,1); UPDATE mesures SET luminosite=0;')
            db.commit()
        finally:db.close()
        before=self.path.read_bytes();r=report(read_plant(self.path,1))
        self.assertEqual(metric(r)['latest_value'],14)
        self.assertEqual(metric(r,'illuminance_lux')['distinct_instants'],0)
        self.assertEqual(self.path.read_bytes(),before)

    def test_inconsistent_boundary_not_silently_ignored(self):
        db=sqlite3.connect(self.path)
        try:
            db.executescript("CREATE TABLE sensor_assignment_boundaries(sensor_id INTEGER,plant_id INTEGER,started_utc TEXT); INSERT INTO sensor_assignment_boundaries VALUES(1,2,'2026-11-30T00:00:00Z');")
            db.commit()
        finally:db.close()
        r=report(read_plant(self.path,1))
        self.assertEqual(r['quality_counts']['assignment_excluded'],1)
        self.assertEqual(metric(r)['distinct_instants'],0)

    def test_journal_references_without_private_free_text(self):
        db=sqlite3.connect(self.path)
        try:
            db.executescript("CREATE TABLE journal_plantes(id INTEGER,plante_id INTEGER,date_heure TEXT,type TEXT,commentaire TEXT); INSERT INTO journal_plantes VALUES(1,1,'2026-12-01T10:00:00Z','evaluation_sante','PRIVATE_FREE_TEXT_DO_NOT_EXPORT');")
            db.commit()
        finally:db.close()
        r=report(read_plant(self.path,1))
        self.assertEqual(len(r['physical_observations']['dated_event_refs']),1)
        self.assertNotIn('PRIVATE_FREE_TEXT_DO_NOT_EXPORT',json.dumps(r))
    def test_limit_no_silent_truncation(self):
        db=sqlite3.connect(self.path)
        try:db.execute("INSERT INTO mesures SELECT 2,date_heure,temperature,humidite,luminosite,conductivite,donnees_brutes,capteur_id FROM mesures");db.commit()
        finally:db.close()
        with self.assertRaisesRegex(SourceError,'row_limit_exceeded'):read_plant(self.path,1,limit=1)
    def test_unknown_plant_and_schema_refused(self):
        with self.assertRaisesRegex(SourceError,'unknown_plant'):read_plant(self.path,2)
        p=self.path.parent/'wrong.sqlite3';db=sqlite3.connect(p);db.close()
        with self.assertRaisesRegex(SourceError,'unsupported_schema'):read_plant(p,1)
    def test_export_cannot_overwrite_source_or_other_file(self):
        before=self.path.read_bytes()
        out=self.path.parent/'prior.json';out.write_text('keep')
        with self.assertRaises(FileExistsError):main(['--demo','--output',str(out)])
        with self.assertRaises(SystemExit):main(['--demo','--output',str(self.path)])
        self.assertEqual(out.read_text(),'keep');self.assertEqual(self.path.read_bytes(),before)


if __name__=='__main__':unittest.main()
