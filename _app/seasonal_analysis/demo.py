"""Fictional in-memory example shared by demo and tests; never opens a file."""
from datetime import datetime,timedelta,timezone
from .core import describe
from .context import enrich

def example():
    a=datetime(2026,12,1,tzinfo=timezone.utc);end=a+timedelta(days=2)
    values=[(8,17),(10,26),(12,22),(14,19),(16,17),(18,16),(20,16),(22,16),(26,16)]
    data={'plant':{'id':1,'name':'Demo'},'sensors':[(1,'Demo')],
          'readings':[(i,(a+timedelta(hours=h)).isoformat(),21,v,300 if 9<=h%24<15 else 0,42,'{"epoch_id":"demo","source":"direct"}',1) for i,(h,v) in enumerate(values,1)],
          'waterings':[(1,1,(a+timedelta(hours=9)).isoformat(),40,None,None,None,None,None,None,None,None),
                       (2,1,(a+timedelta(hours=9,minutes=10)).isoformat(),20,None,None,None,None,None,None,None,None)],
          'boundaries':{1:(1,a.isoformat())},'zero_sensors':set(),'journal':[],'warnings':['fictional_demo_only']}
    report=describe(data,a,end,end,'Europe/Paris')
    weather={'status':'fictional','station':'Demo','warnings':[],
             'rows':[(a.timestamp()+h*3600,20,50,'api',None) for h in range(48)]}
    schedule={'status':'declared_history_not_power_confirmation','history':[{'from':'2026-12-01','start':'09:00','end':'15:00'}]}
    return enrich(data,report,weather,schedule,a,end,'Europe/Paris')
