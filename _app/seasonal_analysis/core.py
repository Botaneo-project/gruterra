"""Pure descriptive S0. No I/O, network, prediction, score or watering action."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
import hashlib
import json
import math
import re
from zoneinfo import ZoneInfo
from .legacy_rules import mask_corrupted_soil,mask_light,construire_sessions_arrosage

UTC=timezone.utc
METRICS={'temperature_c':2,'moisture_pct':3,'illuminance_lux':4,'conductivity_us_cm':5}


def date_value(value,local_zone=None):
    try:
        if not isinstance(value,datetime):
            if not isinstance(value,str) or not re.match(r'^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}',value):return None,'invalid_date'
            value=datetime.fromisoformat(value.replace('Z','+00:00'))
        if value.tzinfo is not None:return value.astimezone(UTC),'explicit_offset'
        if not local_zone:return None,'timezone_unknown'
        zone=ZoneInfo(local_zone)
        possibilities={}
        for fold in (0,1):
            aware=value.replace(tzinfo=zone,fold=fold);at=aware.astimezone(UTC)
            if at.astimezone(zone).replace(tzinfo=None)==value:possibilities[at]=True
        if len(possibilities)!=1:return None,'ambiguous_or_nonexistent_local_time'
        return next(iter(possibilities)),'declared_local_zone'
    except (ValueError,TypeError,AttributeError,OverflowError):return None,'invalid_date'


def unique_metadata(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate_metadata_key')
        result[key]=value
    return result


def metadata(raw):
    if not isinstance(raw,str):return raw if isinstance(raw,dict) else {}
    try:
        value=json.loads(raw,object_pairs_hook=unique_metadata)
        return value if isinstance(value,dict) else {}
    except ValueError as exc:
        return {'_s0_ambiguous_metadata':True} if str(exc)=='duplicate_metadata_key' else {}


def number(value,index):
    if value is None:return None,'missing'
    if isinstance(value,bool):return None,'invalid_numeric'
    try:value=float(value)
    except (ValueError,TypeError,OverflowError):return None,'invalid_numeric'
    if not math.isfinite(value):return None,'non_finite'
    if index==3 and not 0<=value<=100:return None,'outside_soil_range'
    if index in (4,5) and value<0:return None,'negative_value'
    # No invented agronomic range or EC threshold. Light sanity uses existing rule.
    return value,None


def iso(value):return value.isoformat().replace('+00:00','Z') if value else None


def quality(rows,start,end,as_of,local_zone=None,zero_sensors=frozenset(),boundaries=None,plant_id=None):
    boundaries=boundaries or {};counts=Counter();audit=[];prepared=[]
    for row in rows:
        counts['source_rows']+=1
        if len(row)<8:counts['malformed_rows']+=1;continue
        ref=row[0];at,time_status=date_value(row[1],local_zone)
        reasons={};meta=metadata(row[6])
        if at is None:
            counts[time_status]+=1;audit.append({'row_id':ref,'reason':time_status});continue
        if at>as_of:counts['future_rows']+=1;continue
        if not start<=at<end:counts['outside_window']+=1;continue
        counts['window_rows']+=1;counts['time_'+time_status]+=1
        if meta.get('_s0_ambiguous_metadata') is True:
            counts['ambiguous_metadata_excluded']+=1;audit.append({'row_id':ref,'reason':'duplicate_metadata_key'});continue
        if (meta.get('is_test') is True or meta.get('manual_test') is True or meta.get('exclude_from_analysis') is True
                or meta.get('quality') in ('test','invalid','suspect','excluded')):
            counts['metadata_excluded']+=1;audit.append({'row_id':ref,'reason':'explicit_exclusion'});continue
        boundary=boundaries.get(row[7])
        if boundary:
            bound,why=date_value(boundary[1],None)
            if boundary[0]!=plant_id or bound is None or at<bound:
                counts['assignment_excluded']+=1;audit.append({'row_id':ref,'reason':'outside_or_unknown_assignment'});continue
        else:counts['assignment_period_unknown_rows']+=1
        copied=list(row)
        for name,index in METRICS.items():copied[index],reasons[name]=number(row[index],index)
        copied[1]=iso(at)
        epoch=meta.get('epoch_id')
        epoch=str(epoch) if type(epoch) in (str,int) and len(str(epoch))<=128 else None
        prepared.append({'row':copied,'at':at,'reasons':reasons,'epoch':epoch,
                         'source':meta.get('source') if meta.get('source') in ('direct','history','passive','esp32','raspberry') else 'unknown'})
    groups=defaultdict(list)
    for item in prepared:groups[(item['row'][7],item['epoch'])].append(item)
    for (_,epoch),items in groups.items():
        legacy=[]
        for item in items:
            row=list(item['row'])
            if epoch is not None and isinstance(metadata(row[6]).get('raw_hex'),str):row[6]=metadata(row[6])['raw_hex']
            if epoch is None:row[6]=None  # no counter-prefix peer inference across unknown epochs
            legacy.append(row)
        soil_masked,soil_ids=mask_corrupted_soil(legacy)
        masked,light_ids=mask_light(soil_masked,zero_sensors)
        for item,old,new in zip(items,legacy,masked):
            for name,index in METRICS.items():
                if old[index] is not None and new[index] is None:
                    item['reasons'][name]='existing_frame_rule' if item['row'][0] in soil_ids else 'existing_light_policy'
                item['row'][index]=new[index]
    # Group by sensor + timestamp, not raw frame or value. Distinct epochs at the
    # same time are ambiguous and cannot silently become two physical instants.
    instants=defaultdict(list)
    for item in prepared:instants[(item['row'][7],item['epoch'],item['at'])].append(item)
    by_sensor=defaultdict(lambda:{'metrics':{m:[] for m in METRICS},'diagnostics':{m:Counter() for m in METRICS}})
    for (sensor,epoch,at),items in sorted(instants.items(),key=lambda entry:(entry[0][0],entry[0][1] or '',entry[0][2])):
        target=by_sensor[(sensor,epoch)]
        for name,index in METRICS.items():
            diag=target['diagnostics'][name]
            for item in items:
                if item['reasons'][name]:diag[item['reasons'][name]]+=1
            values={item['row'][index] for item in items if item['row'][index] is not None}
            epochs={item['epoch'] for item in items if item['epoch'] is not None}
            if len(values)>1 or len(epochs)>1:
                diag['conflicting_instants']+=1
                audit.append({'row_ids':[i['row'][0] for i in items],'metric':name,'reason':'conflicting_instant'})
                continue
            if not values:continue
            references=sorted(item['row'][0] for item in items if item['row'][index] is not None)
            diag['duplicate_rows_collapsed']+=max(0,len(references)-1)
            target['metrics'][name].append({'at':at,'value':next(iter(values)),'refs':references})
        for item in items:
            rejected={k:v for k,v in item['reasons'].items() if v and v!='missing'}
            if rejected:audit.append({'row_id':item['row'][0],'reasons':rejected})
    counts['eligible_row_candidates']=len(prepared);counts['distinct_sensor_epoch_instants']=len(instants)
    sources=dict(Counter(item['source'] for item in prepared))
    return dict(counts=dict(counts),sensors=dict(by_sensor),audit=audit,provenance_counts=sources)


def series_summary(points):
    gaps=[(b['at']-a['at']).total_seconds()/3600 for a,b in zip(points,points[1:])]
    return {'distinct_instants':len(points),'occupied_utc_hours':len({p['at'].replace(minute=0,second=0,microsecond=0) for p in points}),
            'first_at':iso(points[0]['at']) if points else None,'last_at':iso(points[-1]['at']) if points else None,
            'observed_span_h':(points[-1]['at']-points[0]['at']).total_seconds()/3600 if len(points)>1 else 0,
            'largest_gap_h':max(gaps,default=None),'minimum':min((p['value'] for p in points),default=None),
            'maximum':max((p['value'] for p in points),default=None),'latest_value':points[-1]['value'] if points else None,
            'units':'per metric; no temporal interpolation', 'mean':None}


def water_sessions(rows,as_of,local_zone):
    valid=[];rejected=[]
    for row in rows:
        at,why=date_value(row[2],local_zone)
        if at is None or at>as_of:rejected.append(row[0]);continue
        copied=list(row);copied[2]=at
        volume=copied[3]
        if isinstance(volume,bool):copied[3]=None
        else:
            try:
                value=float(volume) if volume is not None else None
                if value is not None and (not math.isfinite(value) or value<0):copied[3]=None
            except (TypeError,ValueError,OverflowError):copied[3]=None
        valid.append(copied)
    return construire_sessions_arrosage(valid),rejected


def cycle_summary(session,points,stop,as_of,next_start=None):
    start,end=session['date_debut'],session['date_fin']
    assessment_at=min(as_of,stop)
    before=[p for p in points if start-timedelta(hours=24)<=p['at']<start]
    after=[p for p in points if end<p['at']<stop]
    during=[p for p in points if start<=p['at']<=end and p['at']<stop]
    during_peak=max(during,key=lambda p:p['value']) if during else None
    baseline=before[-1] if before else None;peak=max(after,key=lambda p:p['value']) if after else None
    latest=after[-1] if after else None
    result={'session_start':iso(start),'session_end':iso(end),'apport_ids':[r[0] for r in session['apports']],
            'volume_ml':session['quantite_totale_ml'],'known_volume_ml':session['quantite_connue_ml'],
            'partial_volume':session['quantite_partielle'],'next_session':iso(next_start),
            'baseline':dict(at=iso(baseline['at']),value=baseline['value'],refs=baseline['refs']) if baseline else None,
            'peak':dict(at=iso(peak['at']),value=peak['value'],refs=peak['refs']) if peak else None,
            'latest':dict(at=iso(latest['at']),value=latest['value'],refs=latest['refs']) if latest else None,
            'peak_scope':'eligible_instants_in_analysis_window_strictly_after_session_end',
            'during_session_peak':dict(at=iso(during_peak['at']),value=during_peak['value'],refs=during_peak['refs']) if during_peak else None,
            'during_session_distinct_instants':len(during),'post_session_distinct_instants':len(after),
            'return_state':'insufficient','return_since':None,'endpoint_rate_pct_points_per_day':None,
            'rate_window_h':None,'limits':['local_probe_only','endpoint_rate_not_constant_drying_speed']}
    if not baseline:result['limits'].append('pre_watering_baseline_missing_or_older_than_24h')
    if during:result['limits'].append('intermediate_apport_response_separate_from_post_session_peak')
    if not after:return result
    if peak:
        tail=[p for p in after if p['at']>=peak['at']]
        summary=series_summary(tail);span=summary['observed_span_h']
        if len(tail)>=4 and summary['occupied_utc_hours']>=4 and span>=6 and (summary['largest_gap_h'] or 0)<=8:
            result['endpoint_rate_pct_points_per_day']=(latest['value']-peak['value'])/span*24
            result['rate_window_h']=span
        if baseline and peak['value']>baseline['value']:
            if latest['value']>baseline['value']:result['return_state']='above'
            else:
                below=[]
                for p in reversed(tail):
                    if p['value']>baseline['value']:break
                    below.append(p)
                below.reverse();s=series_summary(below)
                # Historical cycles are assessed at their own observation cutoff,
                # not invalidated merely because today is several months later.
                recent=(assessment_at-latest['at']).total_seconds()<=48*3600
                if s['occupied_utc_hours']>=4 and s['observed_span_h']>=6 and (s['largest_gap_h'] or 0)<=8 and recent:
                    result['return_state']='sustained_observed';result['return_since']=iso(below[0]['at'])
                else:result['return_state']='insufficient_return'
    if next_start and result['return_state']!='sustained_observed':result['limits'].append('return_not_confirmed_before_next_watering')
    if assessment_at-latest['at']>timedelta(hours=48):result['limits'].append('last_reading_older_than_48h_at_cycle_cutoff')
    return result


def describe(data,start,end,as_of,local_zone=None):
    for value in (start,end,as_of):
        if not isinstance(value,datetime) or value.tzinfo is None:raise ValueError('explicit_utc_bounds_required')
    start,end,as_of=(v.astimezone(UTC) for v in (start,end,as_of))
    if not start<end or end>as_of:raise ValueError('invalid_analysis_window')
    q=quality(data['readings'],start,end,as_of,local_zone,data['zero_sensors'],data['boundaries'],data['plant']['id'])
    sessions,bad_water=water_sessions(data['waterings'],as_of,local_zone)
    sensors=[]
    for sensor,name in data['sensors']:
        segments=[(epoch,item) for (sid,epoch),item in q['sensors'].items() if sid==sensor]
        if not segments:segments=[(None,{'metrics':{m:[] for m in METRICS},'diagnostics':{m:{} for m in METRICS}})]
        for epoch,item in sorted(segments,key=lambda e:e[0] or ''):
            cycles=[]
            for i,session in enumerate(sessions):
                following=sessions[i+1]['date_debut'] if i+1<len(sessions) else None
                stop=min(end,following) if following else end
                if session['date_debut']>=end or (following and following<=start):continue
                c=cycle_summary(session,item['metrics']['moisture_pct'],stop,as_of,following)
                if session['date_debut']<start:c['limits'].append('cycle_started_before_analysis_window')
                if item['diagnostics']['moisture_pct'].get('conflicting_instants',0):
                    c['return_state']='insufficient_conflicting_soil';c['return_since']=None
                    c['endpoint_rate_pct_points_per_day']=None;c['rate_window_h']=None
                    c['limits'].append('soil_conflicts_in_analysis_window')
                if epoch is None:c['limits'].append('epoch_unknown')
                if len(segments)>1:c['limits'].append('sensor_epoch_segments_not_pooled')
                cycles.append(c)
            sensors.append({'sensor_id':sensor,'sensor_name':name,'epoch':epoch,
                            'metrics':{m:dict(series_summary(points),diagnostics=dict(item['diagnostics'][m])) for m,points in item['metrics'].items()},
                            'cycles':cycles})
    journal=[]
    for ref,stamp,kind in data['journal']:
        at,why=date_value(stamp,local_zone)
        if at and start<=at<end:journal.append({'ref':ref,'at':iso(at),'type':kind})
    warnings=list(data['warnings'])+['no_calibrated_reliability','no_watering_recommendation','no_annual_seasonality_inference','probe_temperature_not_ambient_temperature','counter_peer_rule_not_applied_without_explicit_epoch']
    if q['counts'].get('assignment_period_unknown_rows'):warnings.append('historical_assignment_unverified')
    return {'schema_version':'seasonal-s0-1','quality_rules':'frozen-existing-gruterra-plus-explicit-s0-guards',
            'as_of':iso(as_of),'analysis_period':{'start_inclusive':iso(start),'end_exclusive':iso(end)},
            'plant':data['plant'],'quality_counts':q['counts'],'provenance_counts':q['provenance_counts'],
            'quality_audit':q['audit'],'sensors':sensors,'watering_rows_excluded_for_date':bad_water,
            'physical_observations':{'dated_event_refs':journal,'interpretation':'not_performed','notes_not_exported':True},
            'environment_context':{'status':'not_loaded_in_s0','air_temperature':None,'relative_humidity':None,'vpd':None},
            'light_context':{'status':'lux_quality_only_in_s0','lamp_schedule':'not_loaded','natural_artificial_split':'unknown'},
            'calendar_context':{'local_zone_declared':local_zone,'season':None,'hemisphere':None},
            'reliability':{key:{'status':('limited_descriptive' if any(s['metrics'][m]['distinct_instants'] for s in sensors for m in METRICS) else 'unavailable') if key=='measurements' else 'not_evaluated',
                                 'percentage':None,'calibration_version':None}
                           for key in ('measurements','seasonal_model','recommendation')},
            'warnings':warnings}
