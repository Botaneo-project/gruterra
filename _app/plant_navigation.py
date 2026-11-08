"""Plant navigation and source metadata. No network or plant database writes."""
import os


class Selection:
    def __init__(self):
        self.ids=[];self.current=None;self.view='summary';self.history={}

    def update(self, ids):
        self.ids=list(dict.fromkeys(ids))
        if self.current not in self.ids:self.current=self.ids[0] if self.ids else None

    def move(self, delta):
        if self.current not in self.ids:return False
        index=self.ids.index(self.current)+delta
        if not 0<=index<len(self.ids):return False
        self.current=self.ids[index];return True


def connected_mappings():
    """Read associations only; never decrypt a token just to render navigation."""
    if os.environ.get('BOTANEO_DEMO')=='1':
        return [{'plant_id':4,'hardware_id':'zigbee:0011223344556677','metric':'illuminance','test_data':True}]
    from botaneo_config import CONFIG_DIR,lire_json
    path=CONFIG_DIR/'home_assistant.local.json'
    if not path.exists():return []
    data=lire_json(path)
    if not isinstance(data,dict) or not isinstance(data.get('entities'),list):raise ValueError('associations_unavailable')
    return [row for row in data['entities'] if isinstance(row,dict)]


def has_sensor(plant_id,local_sensor,mappings):
    return bool(local_sensor or any(row.get('plant_id')==plant_id for row in mappings))


def needs_attention(alerts):
    return any(alert.get('niveau') in ('danger','attention') for alert in alerts)
