"""Conservative history completion from an additive export status snapshot."""
from botaneo_dates import vers_utc


def history_state(metadata, sensors, since):
    if not isinstance(metadata, dict):
        return 'unknown'
    wanted={str(s).upper() for s in sensors}
    if not wanted:
        return 'unknown'
    latest={}
    for run in metadata.get('history',[]):
        sensor=str(run.get('sensor_id','')).upper()
        started=vers_utc(run.get('started_at'))
        if sensor in wanted and started and started>=since:
            previous=latest.get(sensor)
            if previous is None or started>vers_utc(previous['started_at']):
                latest[sensor]=run
    busy=bool(metadata.get('running') or metadata.get('request_pending'))
    if wanted<=latest.keys() and all(latest[s].get('status')=='complete' and vers_utc(latest[s].get('finished_at')) for s in wanted):
        return 'pending' if busy else 'complete'
    if busy:
        return 'pending'
    if any(run.get('status') in ('failed','partial','interrupted') for run in latest.values()):
        return 'partial'
    return 'unknown'
