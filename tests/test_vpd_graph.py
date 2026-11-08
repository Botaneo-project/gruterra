import unittest
from datetime import date
from netatmo_environment_ui import vpd_graph_points, draw_vpd_graph


class Canvas:
    def __init__(self): self.lines=[]
    def winfo_width(self): return 500
    def winfo_height(self): return 170
    def delete(self,*args,**kwargs): pass
    def create_line(self,*args,**kwargs): self.lines.append(kwargs)
    def create_text(self,*args,**kwargs): pass
    def create_oval(self,*args,**kwargs): pass


class VpdGraphTests(unittest.TestCase):
    def test_chronological_order_and_observed_values(self):
        points,maximum=vpd_graph_points([{'day':'2026-11-03','count':5,'vpd':0.9},
                                         {'day':'2026-11-01','count':2,'vpd':0.6}],500,170)
        self.assertEqual([p[0] for p in points],[date(2026,11,1),date(2026,11,3)])
        self.assertEqual([p[1] for p in points],[0.6,0.9])
        self.assertGreater(maximum,0.9)
    def test_no_connection_across_missing_day(self):
        canvas=Canvas(); palette={'BORDER':'grid','SECONDARY':'text','TEXT':'text','BLUE':'blue'}
        rows=[{'day':'2026-11-01','count':2,'vpd':0.6}, {'day':'2026-11-03','count':3,'vpd':0.9}]
        draw_vpd_graph(canvas,rows,palette)
        self.assertFalse(any(line.get('fill')=='blue' for line in canvas.lines))
        rows.append({'day':'2026-11-02','count':2,'vpd':0.7})
        canvas.lines.clear();draw_vpd_graph(canvas,rows,palette)
        self.assertEqual(sum(line.get('fill')=='blue' for line in canvas.lines),2)
    def test_empty_and_missing_values(self):
        self.assertEqual(vpd_graph_points([],500,170)[0],[])
        self.assertEqual(vpd_graph_points([{'day':'2026-11-01','count':0,'vpd':0.5}],500,170)[0],[])
