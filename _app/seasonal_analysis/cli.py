"""Explicit, optional report export; never connects to services or actuators."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
from .core import describe,date_value
from .reader import read_plant,list_plants


def demo_data():
    values=[('2026-12-01T08:00:00Z',17),('2026-12-01T10:00:00Z',26),
            ('2026-12-01T12:00:00Z',22),('2026-12-01T14:00:00Z',19),
            ('2026-12-01T16:00:00Z',17),('2026-12-01T18:00:00Z',16),
            ('2026-12-01T20:00:00Z',16),('2026-12-01T22:00:00Z',16)]
    return {'plant':{'id':1,'name':'FICTIONAL S0 DEMO — not the real Crassula'},'sensors':[(1,'Fictional sensor')],
            'readings':[(i,at,21,soil,300,42,'{"epoch_id":"demo","source":"direct"}',1) for i,(at,soil) in enumerate(values,1)],
            'waterings':[(1,1,'2026-12-01T09:00:00Z',40,None,None,None,None,None,None,None,None),
                         (2,1,'2026-12-01T09:10:00Z',20,None,None,None,None,None,None,None,None)],
            'boundaries':{1:(1,'2026-11-30T00:00:00Z')},'zero_sensors':set(),'journal':[],
            'warnings':['fictional_demo_only']}


def markdown(report):
    lines=['# Bilan descriptif S0 — sans recommandation', '',
           'Plante : '+report['plant']['name'], 'Date de référence : '+report['as_of'],
           'Période : '+json.dumps(report['analysis_period'],ensure_ascii=False), '',
           'Les valeurs décrivent la sonde, pas toute la motte. Aucun pourcentage de confiance calibré.','',
           '## Qualité et provenance','',json.dumps(report['quality_counts'],ensure_ascii=False,indent=2),
           '', 'Origines déclarées : '+json.dumps(report['provenance_counts'],ensure_ascii=False)]
    for sensor in report['sensors']:
        lines+=['','## Sonde '+str(sensor['sensor_id'])+' — époque '+str(sensor['epoch'] or 'inconnue'),'']
        for metric,summary in sensor['metrics'].items():
            lines+=['- '+metric+' : '+json.dumps(summary,ensure_ascii=False)]
        for cycle in sensor['cycles']:
            lines+=['','### Session '+cycle['session_start'],'',json.dumps(cycle,ensure_ascii=False,indent=2)]
    lines+=['','## Limites','',*['- '+w for w in report['warnings']],
            '', 'Air/HR/VPD et programme de lampe non chargés dans S0. Observation physique non interprétée.',
            'Modèle saisonnier et recommandation : non évalués. Aucun conseil d’arrosage.','']
    return '\n'.join(lines)


def main(argv=None):
    p=argparse.ArgumentParser(description='S0 local read-only report; no watering or network')
    p.add_argument('--db',type=Path);p.add_argument('--plant-id',type=int)
    p.add_argument('--list-plants',action='store_true');p.add_argument('--demo',action='store_true')
    p.add_argument('--start');p.add_argument('--end');p.add_argument('--as-of');p.add_argument('--source-zone')
    p.add_argument('--format',choices=('json','markdown'),default='json');p.add_argument('--output',type=Path)
    args=p.parse_args(argv)
    if args.demo and (args.db or args.plant_id or args.list_plants):p.error('demo cannot use a personal source')
    if args.list_plants:
        if not args.db:p.error('--db required')
        result=list_plants(args.db);text=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    else:
        dates=[args.start,args.end,args.as_of]
        if args.demo and not any(dates):dates=['2026-12-01T00:00:00Z','2026-12-02T00:00:00Z','2026-12-02T00:00:00Z']
        bounds=[date_value(value)[0] for value in dates]
        if not all(bounds):p.error('start, end and as-of require explicit ISO offsets')
        if not args.demo and (not args.db or not args.plant_id):p.error('--db and --plant-id required')
        data=demo_data() if args.demo else read_plant(args.db,args.plant_id)
        result=describe(data,*bounds,args.source_zone)
        text=markdown(result) if args.format=='markdown' else json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    if args.output:
        if args.output.suffix.lower() not in ('.md','.json'):p.error('export must be .md or .json')
        if args.db and args.output.resolve()==args.db.resolve():p.error('source cannot be export destination')
        # Exclusive creation: never overwrite any file, database or previous report.
        with args.output.open('x',encoding='utf-8') as stream:stream.write(text)
    else:print(text,end='')


if __name__=='__main__':main()
