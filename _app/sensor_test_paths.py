"""Private per-sensor test archive paths, shared by UI and association."""
import hashlib
from pathlib import Path
from botaneo_config import DATA_DIR


def archive_path(address, demo=False):
    key=hashlib.sha256(address.upper().encode('ascii')).hexdigest()
    return (Path(DATA_DIR)/'sensor_tests'/((('demo-' if demo else '')+key)+'.sqlite3')).resolve()
