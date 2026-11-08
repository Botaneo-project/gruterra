import sys,json,unittest,tkinter as tk
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'_app'))
import raspberry_backup_status as backend
import raspberry_backup_status_ui as ui
class StatusTests(unittest.TestCase):
 def test_last_run_not_false_success_when_never(self):
  data='Id=gruterra-backup-data-mail.service\nLoadState=loaded\nResult=success\nActiveState=inactive\nExecMainStartTimestamp=\nExecMainExitTimestamp=\n\nId=gruterra-backup-data-ftps.service\nLoadState=loaded\nResult=success\nActiveState=inactive\nExecMainStartTimestamp=now\nExecMainExitTimestamp=then\n'
  result=backend.parse(data);self.assertEqual(result['data_mail']['state'],'never');self.assertEqual(result['data_ftps']['state'],'success');self.assertEqual(result['local']['state'],'unavailable')
 def test_running_and_failed(self):
  for active,result,expected in [('active','success','running'),('failed','exit-code','failed')]:
   value=backend.parse('Id=botaneo-backup.service\nLoadState=loaded\nResult='+result+'\nActiveState='+active+'\nExecMainStartTimestamp=t\nExecMainExitTimestamp=t\n');self.assertEqual(value['local']['state'],expected)
 def test_stale_and_schedule_status(self):
  now=datetime(2026,10,29,12,tzinfo=timezone.utc);old=int((now-timedelta(hours=37)).timestamp())
  text='Id=gruterra-backup-data-ftps.service\nLoadState=loaded\nResult=success\nActiveState=inactive\nExecMainStartTimestamp=@'+str(old)+'\nExecMainExitTimestamp=@'+str(old)+'\n\nId=gruterra-backup-data-ftps.timer\nLoadState=loaded\nActiveState=inactive\nUnitFileState=disabled\n'
  row=backend.parse(text,now=now)['data_ftps'];self.assertEqual(row['state'],'stale');self.assertEqual(row['schedule'],'disabled')
 def test_future_clock_and_missing_timer_are_unknown(self):
  now=datetime(2026,10,29,12,tzinfo=timezone.utc);future=int((now+timedelta(hours=1)).timestamp())
  text='Id=botaneo-backup.service\nLoadState=loaded\nResult=success\nActiveState=inactive\nExecMainStartTimestamp=@'+str(future)+'\nExecMainExitTimestamp=@'+str(future)+'\n'
  row=backend.parse(text,now=now)['local'];self.assertEqual(row['state'],'clock_unknown');self.assertEqual(row['schedule'],'unknown')
 def test_demo_never_contacts_network(self):
  def forbidden(*a,**k):raise AssertionError('network')
  self.assertTrue(backend.read_status(demo=True,runner=forbidden)['demo'])
class WindowTests(unittest.TestCase):
 def test_demo_themes_languages_small_window(self):
  root=tk.Tk();root.withdraw()
  try:
   for lang in ('fr','en'):
    translations=json.loads((ROOT/'_app/locales'/f'{lang}.json').read_text(encoding='utf-8'))
    for light in (True,False):
     pal={'card':'#f3f6f2' if light else '#1a2521','bg':'#fff' if light else '#111916','text':'#17241c' if light else '#eff9f1','secondary':'#345342' if light else '#acc9b4','button_bg':'#d2e6d7' if light else '#203c2c','button_fg':'#124a26' if light else '#c4efcd'}
     w=ui.open_window(root,palette=pal,t=lambda key:translations[key],demo=True);w.geometry('430x350');root.update();root.after(100,root.quit);root.mainloop()
     buttons=[child for child in w.winfo_children() if isinstance(child,tk.Frame)][0].winfo_children()
     self.assertEqual(len(buttons),3);buttons[1].invoke();self.assertTrue(w.winfo_exists());w.destroy();root.update()
  finally:root.destroy()
if __name__=='__main__':unittest.main()
