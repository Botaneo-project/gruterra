from pathlib import Path
import sys,unittest
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from light_schedule import analyse,selected_window_summary
from light_window_ui import graph_layout,observation_summary,point_time_label
from home_assistant_dashboard import period_bounds
from home_assistant_sensors import prepare

class ClockChangeTests(unittest.TestCase):
    def points(self):
        return [{'at':'2026-10-25T02:30:00+02:00','lux':10},
                {'at':'2026-10-25T02:30:00+01:00','lux':30},
                {'at':'2026-10-25T03:15:00+01:00','lux':50}]
    def test_repeated_hour_keeps_three_distinct_instants(self):
        result=selected_window_summary(self.points(),{'start':'00:00','end':'04:00'})
        self.assertEqual(result['count'],3);self.assertEqual(result['mean'],30)
    def test_same_instant_other_offset_is_not_an_extra_measurement(self):
        points=self.points()+[{'at':'2026-10-25T00:30:00Z','lux':10}]
        self.assertEqual(selected_window_summary(points,{'start':'00:00','end':'04:00'})['count'],3)
    def test_graph_and_gap_use_elapsed_time(self):
        group=analyse(list(reversed(self.points())),'00:00','04:00')[0]
        layout=graph_layout(group,'00:00','04:00',600,235)
        self.assertEqual([p['lux'] for p in layout['points']],[10,30,50])
        self.assertLess(layout['points'][0]['x'],layout['points'][1]['x'])
        self.assertNotEqual(point_time_label(layout['points'][0]),point_time_label(layout['points'][1]))
        self.assertEqual((layout['end_instant']-layout['begin_instant']).total_seconds(),5*3600)
        self.assertEqual(observation_summary(group,'00:00','04:00','2026-10-25T04:00:00Z')['largest_gap_seconds'],3600)
    def test_closing_time_in_repeated_hour_contains_both_passes(self):
        group=analyse(self.points(),'02:00','02:45')[0]
        layout=graph_layout(group,'02:00','02:45',600,235)
        self.assertEqual(len(layout['points']),2)
        self.assertTrue(all(layout['left']<=p['x']<=layout['right'] for p in layout['points']))
    def test_ha_day_is_25_hours_and_spring_day_is_23(self):
        for day,hours in [('25/10/2026',25),('29/03/2026',23)]:
            begin,end=period_bounds('day',day)
            self.assertEqual((datetime.fromisoformat(end)-datetime.fromisoformat(begin)).total_seconds(),hours*3600)
    def test_daytime_schedule_stays_at_same_wall_hours(self):
        points=[{'at':'2026-10-24T07:00:00Z','lux':10},{'at':'2026-10-25T08:00:00Z','lux':20}]
        groups=analyse(points,'09:00','10:00')
        self.assertEqual([g['count'] for g in groups],[1,1])
    def test_ha_repeated_hour_keeps_both_ids_and_replay(self):
        from home_assistant_history import decode_history
        mapping={'entity_id':'sensor.fictional_lux','device_id':'fictional','model':'fictional','metric':'illuminance','hardware_id':'zigbee:0x0011223344556677'}
        states=[{'entity_id':mapping['entity_id'],'state':'10','attributes':{'unit_of_measurement':'lx'},'last_updated':p['at']} for p in self.points()[:2]]
        rows=decode_history([states+states],[mapping],instance_id='fictional',start='2026-10-25T00:00:00Z',end='2026-10-25T04:00:00Z',received_at='2026-10-25T05:00:00Z')
        self.assertEqual(len(rows),2)
        self.assertNotEqual(rows[0]['observation_id'],rows[1]['observation_id'])

if __name__=='__main__':unittest.main()
