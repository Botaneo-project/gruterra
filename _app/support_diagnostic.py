"""Bounded diagnostic journal. Closed vocabulary; never accepts free-form text.

Independent of application imports: usable before recovery, Tk and database.
Exports revalidate every record instead of trusting local journal contents.
"""
from __future__ import annotations
import atexit
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import re
import stat
import sys
import threading
import time
import uuid
import zipfile
from contextlib import contextmanager

EVENTS = frozenset({'startup', 'ui_created', 'ui_ready', 'shutdown', 'exception', 'scan_start',
                    'scan_done', 'scan_failed', 'sync_start', 'sync_done',
                    'sync_failed', 'netatmo_refresh_ok', 'netatmo_http_error',
                    'netatmo_network_error', 'instance_busy'})
COMPONENTS = frozenset({'launcher', 'ui', 'thread', 'bluetooth', 'sync', 'netatmo'})
ERRORS = frozenset({'OSError', 'PermissionError', 'FileNotFoundError', 'TimeoutError',
                   'ConnectionError', 'ValueError', 'TypeError', 'RuntimeError',
                   'ImportError', 'ModuleNotFoundError', 'AttributeError', 'KeyError',
                   'IndexError', 'NameError', 'SyntaxError', 'TclError',
                   'OperationalError', 'IntegrityError', 'OtherError'})
MODULES = frozenset({'Lancer_Gruterra.py', 'Lancer_Demo.py', 'interface.py',
                    'sensor_setup_ui.py', 'sensor_discovery.py', 'raspberry_sync.py',
                    'weather_sync.py', 'home_assistant_sync.py', 'sync_miflora.py',
                    'database.py', 'instance_botaneo.py', 'support_diagnostic.py',
                    'sauvegarde_utilisateur.py', 'botaneo_update.py'})
MAX_BYTES = 2 * 1024 * 1024
MAX_FILES = 5
MAX_AGE_DAYS = 14
MAX_RECORD = 4096
_active = None


def _linked(path):
    for item in (path, *path.parents):
        if item.is_symlink():
            return True
        junction = getattr(item, 'is_junction', None)
        if callable(junction):
            if junction():
                return True
        else:
            # Python 3.10/3.11: conservatively reject all Windows reparse points.
            try:
                attributes = getattr(item.lstat(), 'st_file_attributes', 0)
            except FileNotFoundError:
                continue
            if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return True
    return False


@contextmanager
def _write_lock(path):
    lock = path / '.write.lock'
    if _linked(lock):
        raise OSError('linked journal')
    with lock.open('a+b') as stream:
        if stream.seek(0, 2) == 0:
            stream.write(b'0'); stream.flush()
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def directory(root, demo=False):
    root = Path(root)
    if demo:
        return root / '_app' / 'data' / 'demo' / 'diagnostics'
    return Path(os.environ.get('BOTANEO_DATA_DIR', str(root / '_app' / 'data'))) / 'diagnostics'


def _time(value):
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc).isoformat(timespec='seconds')
    except (ValueError, OverflowError):
        return None


def clean(row):
    """Projection onto a strictly typed, bounded schema; ignore all unknown fields."""
    if not isinstance(row, dict):
        return None
    if any(not isinstance(row.get(k), str) for k in ('event', 'component', 'mode')):
        return None
    if row.get('event') not in EVENTS or row.get('component') not in COMPONENTS:
        return None
    stamp = _time(row.get('utc'))
    if stamp is None or row.get('mode') not in ('real', 'demo'):
        return None
    session = row.get('session')
    if not isinstance(session, str) or not re.fullmatch(r'[0-9a-f]{32}', session):
        return None
    out = {k: row[k] for k in ('event', 'component', 'mode', 'session')}
    out['utc'] = stamp
    for key, maximum in (('duration_ms', 7*86400000), ('count', 10000000), ('http_status', 599)):
        value = row.get(key)
        if type(value) is int and 0 <= value <= maximum and (key != 'http_status' or value >= 100):
            out[key] = value
    if isinstance(row.get('error'), str) and row.get('error') in ERRORS:
        out['error'] = row['error']
    frames = row.get('frames', [])
    if isinstance(frames, list):
        out['frames'] = [{'module': f['module'], 'line': f['line']} for f in frames[:12]
                         if isinstance(f, dict) and isinstance(f.get('module'), str) and f.get('module') in MODULES
                         and type(f.get('line')) is int and 0 < f['line'] < 1000000]
    return out


class Journal:
    def __init__(self, path, *, demo=False):
        self.path = Path(path)
        self.mode = 'demo' if demo else 'real'
        self.session = uuid.uuid4().hex
        self.lock = threading.RLock()
        self.available = True

    def emit(self, event, component, **fields):
        try:
            row = clean(dict(fields, event=event, component=component, mode=self.mode,
                             session=self.session, utc=datetime.now(timezone.utc).isoformat()))
            if row is None:
                return False
            data = (json.dumps(row, ensure_ascii=True, separators=(',', ':'))+'\n').encode('ascii')
            with self.lock:
                self.path.mkdir(parents=True, exist_ok=True)
                if _linked(self.path):
                    return False
                with _write_lock(self.path):
                    files = [self.path / f'events-{i}.jsonl' for i in range(MAX_FILES)]
                    if any(_linked(p) for p in files):
                        return False
                    cutoff = time.time() - MAX_AGE_DAYS * 86400
                    for p in files:
                        if p.exists() and p.stat().st_mtime < cutoff:
                            p.unlink()
                    if files[0].exists() and (files[0].stat().st_size + len(data) > MAX_BYTES or
                            datetime.fromtimestamp(files[0].stat().st_mtime, timezone.utc).date() != datetime.now(timezone.utc).date()):
                        files[-1].unlink(missing_ok=True)
                        for i in range(MAX_FILES-2, -1, -1):
                            if files[i].exists():
                                os.replace(files[i], files[i+1])
                    with files[0].open('ab') as stream:
                        stream.write(data)
            self.available = True
            return True
        except Exception:
            self.available = False
            return False

    def exception(self, kind, tb, component='launcher'):
        # Never stringify the exception, filename, function name or local variables.
        frames = []
        while tb is not None:
            name = Path(tb.tb_frame.f_code.co_filename).name
            if name in MODULES:
                frames.append({'module': name, 'line': tb.tb_lineno})
            tb = tb.tb_next
        error = getattr(kind, '__name__', '')
        self.emit('exception', component, error=error if error in ERRORS else 'OtherError', frames=frames[-12:])


def emit(event, component, **fields):
    return _active.emit(event, component, **fields) if _active else False


def exception(kind, tb, component='ui'):
    if _active:
        _active.exception(kind, tb, component)


def ensure_initialized(root=None, *, demo=None):
    """Also cover direct interface launches; never add duplicate hooks or sessions."""
    if _active is not None:
        return _active
    if root is None:
        root = Path(__file__).resolve().parent.parent
    if demo is None:
        demo = os.environ.get('BOTANEO_DEMO') == '1'
    return initialize(root, demo=demo)


def initialize(root, *, demo=False):
    global _active
    _active = Journal(directory(root, demo), demo=demo)
    _active.emit('startup', 'launcher')
    # Keep Python's usual reporting; only the durable diagnostic is sanitized.
    previous = sys.excepthook
    def unhandled(kind, value, tb):
        exception(kind, tb, 'launcher')
        previous(kind, value, tb)
    sys.excepthook = unhandled
    previous_thread = threading.excepthook
    def thread_error(args):
        exception(args.exc_type, args.exc_traceback, 'thread')
        previous_thread(args)
    threading.excepthook = thread_error
    atexit.register(lambda: emit('shutdown', 'launcher'))
    return _active


def attach_tk(root):
    previous = root.report_callback_exception
    def callback(kind, value, tb):
        exception(kind, tb, 'ui')
        previous(kind, value, tb)
    root.report_callback_exception = callback


def snapshot(root, *, demo=False, days=7):
    """Read only fixed journal names; never configs, databases, legacy logs or photos."""
    path = directory(root, demo)
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=max(1, min(MAX_AGE_DAYS, int(days))))
    rows, rejected = [], 0
    for i in range(MAX_FILES):
        file = path / f'events-{i}.jsonl'
        if _linked(file):
            continue
        try:
            with file.open('rb') as stream:
                consumed = 0
                while consumed < MAX_BYTES:
                    line = stream.readline(MAX_RECORD+1)
                    if not line:
                        break
                    consumed += len(line)
                    if len(line) > MAX_RECORD:
                        rejected += 1
                        break
                    try:
                        row = clean(json.loads(line))
                    except (ValueError, TypeError, UnicodeError):
                        row = None
                    if row and row['mode'] == ('demo' if demo else 'real') and cutoff <= datetime.fromisoformat(row['utc']) <= now:
                        rows.append(row)
                    else:
                        rejected += 1
        except OSError:
            continue
    rows.sort(key=lambda row: row['utc'])
    version = 'unknown'
    try:
        value = (Path(root) / 'VERSION').read_text(encoding='utf-8').strip()
        if re.fullmatch(r'\d{1,3}\.\d{1,3}\.\d{1,3}(?:-[a-z0-9.]{1,20})?', value):
            version = value
    except OSError:
        pass
    manifest = {'schema_version': 1, 'created_utc': now.isoformat(timespec='seconds'),
                'application_version': version, 'python_version': '.'.join(map(str, sys.version_info[:3])),
                'platform': 'Windows' if sys.platform == 'win32' else 'Other',
                'mode': 'demo' if demo else 'real', 'days': int(days), 'events': len(rows),
                'discarded_records': rejected, 'collection': 'local_only',
                'files': ['manifest.json', 'events.jsonl']}
    return {'manifest': manifest, 'events': rows}


def export(root, destination, *, demo=False, days=7):
    bundle = snapshot(root, demo=demo, days=days)
    return export_bundle(bundle, destination)


class DestinationExists(RuntimeError):
    pass


def dated_name():
    return "Gruterra-diagnostic-" + datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S") + ".zip"


def export_new_bundle(bundle, destination):
    destination = Path(destination)
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S")
    for index in range(100):
        candidate = destination if index == 0 else destination.with_name(destination.stem + "_" + stamp + "_" + str(index) + ".zip")
        try:
            export_bundle(bundle, candidate)
            return candidate
        except DestinationExists:
            continue
    raise RuntimeError("diagnostic_export_failed")


def export_bundle(bundle, destination):
    # Only accept the snapshot schema generated by this module, never arbitrary files.
    manifest = bundle['manifest']
    expected = {'schema_version', 'created_utc', 'application_version', 'python_version',
                'platform', 'mode', 'days', 'events', 'discarded_records', 'collection', 'files'}
    has_pi = 'raspberry' in bundle
    files = ['manifest.json', 'events.jsonl'] + (['raspberry.json'] if has_pi else [])
    if set(manifest) != expected or manifest['files'] != files:
        raise ValueError('diagnostic_schema_invalid')
    if has_pi:
        import raspberry_support
        if manifest['mode'] == 'demo' or raspberry_support.clean(bundle['raspberry']) != bundle['raspberry']:
            raise ValueError('diagnostic_schema_invalid')
    if (manifest['schema_version'] != 1 or manifest['mode'] not in ('real', 'demo')
        or manifest['platform'] not in ('Windows', 'Other') or manifest['collection'] != 'local_only'
        or _time(manifest['created_utc']) != manifest['created_utc']
        or not re.fullmatch(r'(?:unknown|\d{1,3}\.\d{1,3}\.\d{1,3}(?:-[a-z0-9.]{1,20})?)', str(manifest['application_version']))
        or not re.fullmatch(r'\d{1,3}\.\d{1,3}\.\d{1,3}', str(manifest['python_version']))
        or any(type(manifest[k]) is not int or not 0 <= manifest[k] <= 10000000 for k in ('days', 'events', 'discarded_records'))
        or manifest['events'] != len(bundle['events'])):
        raise ValueError('diagnostic_schema_invalid')
    if any(clean(row) != row for row in bundle['events']):
        raise ValueError('diagnostic_schema_invalid')
    destination = Path(destination)
    # Exclusive creation: never overwrite a user's existing archive or follow a link.
    try:
        with destination.open('xb') as stream:
            try:
                with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                    archive.writestr('manifest.json', json.dumps(bundle['manifest'], indent=2))
                    archive.writestr('events.jsonl', ''.join(json.dumps(r, separators=(',', ':'))+'\n' for r in bundle['events']))
                    if has_pi:
                        archive.writestr('raspberry.json', json.dumps(bundle['raspberry'], ensure_ascii=False, indent=2))
            except BaseException:
                stream.close()
                destination.unlink(missing_ok=True)
                raise
    except FileExistsError:
        raise DestinationExists('diagnostic_destination_exists') from None
    except OSError:
        raise RuntimeError('diagnostic_export_failed') from None
    return bundle['manifest']
