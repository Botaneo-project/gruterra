"""Read-only discovery: never connect to BLE devices or register a sensor."""
import os
import re

BLE_SCAN_SECONDS = 8


def ble_candidates(advertisements, occupied=()):
    occupied={str(value).replace('-',':').upper() for value in occupied}
    found={}
    for device, advertisement in advertisements.values():
        address=str(device.address).upper()
        if not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}',address):continue
        name=str(advertisement.local_name or device.name or '')[:80]
        supported=any(part in name.lower() for part in ('flower care','flower mate','hhcc','miflora','mi flora'))
        found[address]={'address':address,'name':name or address,'supported':supported,'occupied':address in occupied}
    return sorted(found.values(),key=lambda row:(not row['supported'],row['name'].casefold(),row['address']))


async def discover_ble(occupied=()):
    if os.environ.get('BOTANEO_DEMO')=='1':
        return [{'address':'AA:BB:CC:00:00:01','name':'Flower care · Demo','supported':True,'occupied':False}]
    from bleak import BleakScanner
    return ble_candidates(await BleakScanner.discover(timeout=BLE_SCAN_SECONDS,return_adv=True),occupied)


def discover_ha(config,requester=None):
    """Explicit read of bounded state listing; returns no credentials or raw attributes."""
    if os.environ.get('BOTANEO_DEMO')=='1':
        return {'ok':True,'rows':[{'entity_id':'sensor.demo_illuminance','metric':'illuminance'}]}
    session=None;response=None
    try:
        from home_assistant_client import validate_config
        # Reuse connection validation without treating an unapproved entity as authorized.
        draft={**config,'schema_version':1,'enabled':True,'instance_id':'discovery',
               'entities':[{'entity_id':'sensor.discovery','device_id':'discovery','model':'discovery','metric':'illuminance'}]}
        base,token,_=validate_config(draft)
        if requester is None:
            import requests
            session=requests.Session();session.trust_env=False;requester=session.get
        response=requester(base+'/api/states',headers={'Authorization':'Bearer '+token,'Accept':'application/json'},timeout=(5,15),stream=True,allow_redirects=False)
        if response.status_code!=200:return {'ok':False,'rows':[],'code':'http_error','status':response.status_code}
        body=bytearray()
        for chunk in response.iter_content(chunk_size=8192):
            body.extend(chunk)
            if len(body)>2*1024*1024:raise ValueError('too_large')
        import json
        states=json.loads(body.decode('utf-8'))
        if not isinstance(states,list) or len(states)>10000:raise ValueError('invalid_response')
        rows=[]
        for state in states:
            if not isinstance(state,dict):continue
            entity=state.get('entity_id','');attrs=state.get('attributes') or {}
            if not isinstance(entity,str) or not re.fullmatch(r'sensor\.[a-z0-9_]+',entity) or not isinstance(attrs,dict):continue
            cls=attrs.get('device_class');unit=attrs.get('unit_of_measurement')
            metric=None
            if cls=='moisture' and unit=='%':metric='soil_moisture'
            elif cls=='humidity' and unit=='%':metric='soil_moisture' if any(x in entity for x in ('soil','substrate')) else 'air_humidity'
            elif cls=='temperature' and unit in ('°C','°F'):metric='temperature'
            elif cls=='illuminance' and unit in ('lx','lux'):metric='illuminance'
            if metric:rows.append({'entity_id':entity,'metric':metric})
        return {'ok':True,'rows':rows}
    except Exception:return {'ok':False,'rows':[],'code':'discovery_failed'}
    finally:
        if response is not None:response.close()
        if session is not None:session.close()
