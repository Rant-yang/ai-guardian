"""Explicit release checks. No user, session, host or event identifiers on the wire."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
REPO = 'Rant-yang/ai-guardian'
ASSET = 'AI-Guardian-Windows.zip'
LATEST = f'https://api.github.com/repos/{REPO}/releases/latest'
MAX_PACKAGE = 21_000_000
DAY = 86400


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}', value):
        raise ValueError('invalid release version')
    return tuple(map(int, value.split('.')))


def current(root):
    value = (root/'guardian/VERSION.txt').read_text('ascii').strip()
    version(value)
    return value


def packaged(root):
    return (root/'BUNDLE_MANIFEST.json').is_file() and not (root/'.git').exists()


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if (req.full_url == LATEST or target.scheme != 'https' or
                target.netloc not in ('release-assets.githubusercontent.com', 'objects.githubusercontent.com')):
            raise ValueError('unexpected release redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    request = urllib.request.Request(url, headers={'User-Agent': 'AI-Guardian-Updates',
        'Accept': 'application/vnd.github+json' if url == LATEST else 'application/octet-stream'})
    with urllib.request.build_opener(ReleaseRedirect()).open(request, timeout=12) as response:
        if response.status != 200:
            raise ValueError('unexpected response')
        raw = response.read(limit + 1)
        if len(raw) > limit:
            raise ValueError('response too large')
        return raw


@dataclass(frozen=True)
class Release:
    number: str
    digest: str
    size: int

    @property
    def url(self):
        return f'https://github.com/{REPO}/releases/download/v{self.number}/{ASSET}'

    def download(self):
        data = fetch(self.url, self.size)
        if len(data) != self.size or hashlib.sha256(data).hexdigest() != self.digest:
            raise ValueError('release integrity mismatch')
        return data


def latest():
    data = json.loads(fetch(LATEST, 512_000))
    tag = data['tag_name']
    if data['draft'] is not False or data['prerelease'] is not False or not tag.startswith('v'):
        raise ValueError('not a stable release')
    version(tag[1:])
    asset, = [a for a in data['assets'] if a['name'] == ASSET]
    if (asset['state'] != 'uploaded' or type(asset['size']) is not int or not 0 < asset['size'] <= MAX_PACKAGE
            or not re.fullmatch('sha256:[0-9a-f]{64}', asset['digest'])):
        raise ValueError('invalid release asset')
    release = Release(tag[1:], asset['digest'][7:], asset['size'])
    if asset['browser_download_url'] != release.url:
        raise ValueError('unexpected download URL')
    return release


def write_json(path, values):
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_name(uuid.uuid4().hex+'.tmp')
    with temp.open('x', encoding='utf-8') as stream:
        json.dump(values, stream)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def read_json(path):
    try:
        if path.is_symlink() or path.stat().st_size > 4096:
            return {}
        data = json.loads(path.read_bytes())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def launch(release):
    subprocess.Popen([sys.executable, '-B', '-m', 'guardian.update_install',
                      '--confirmed', release.number, release.digest],
                     cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


class Updates:
    def __init__(self, root, data_dir=None):
        self.root = root
        self.number = current(root)
        self.path = data_dir/'updates.json' if data_dir else None
        self.installable = packaged(root) and data_dir == root/'.local' and os.name == 'nt'
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.state = 'idle'
        self.blocked = False
        self.release = None
        self.prefs = read_json(self.path) if self.path else {}
        self.auto = self.prefs.get('auto') is True
        self.result = None
        if self.installable:
            self.result = self.path.with_name('update-result.json')

    def start(self):
        if self.auto and self.path:
            self.schedule()

    def schedule(self):
        def loop():
            while not self.stop.is_set():
                with self.lock:
                    if not self.auto:
                        self.timer = None
                        return
                    due = self.prefs.get('last', 0)
                    if type(due) is not int or due > time.time():
                        due = 0
                    if time.time() >= due + DAY and self.state not in ('checking','installing'):
                        self.check()
                self.stop.wait(60)
        if not getattr(self, 'timer', None):
            self.timer = threading.Thread(target=loop, daemon=True, name='guardian-release-timer')
            self.timer.start()

    def save(self):
        if self.path:
            write_json(self.path, self.prefs)

    def check(self):
        self.blocked = False
        self.state = 'checking'
        self.release = None
        def run():
            try:
                candidate = latest()
                status = 'available' if version(candidate.number) > version(self.number) else 'current'
            except HTTPError as e:
                status = 'no_release' if e.code == 404 else 'offline'
            except OSError:
                status = 'offline'
            except Exception:
                status = 'invalid'
            with self.lock:
                if self.stop.is_set():
                    return
                self.state = status
                if status == 'available':
                    self.release = candidate
                if self.release and self.prefs.get('dismissed') == self.release.number:
                    self.prefs.pop('dismissed', None)
                self.prefs.update(last=int(time.time()), available=self.release.number if self.release else None)
                try:self.save()
                except OSError:pass
        self.worker = threading.Thread(target=run, daemon=True, name='guardian-release-check')
        self.worker.start()

    def snapshot(self):
        with self.lock:
            state = self.state
            if self.result and state in ('installing','idle'):
                outcome = read_json(self.result)
                if outcome.get('status') in ('updated','restored','failed','recovery','busy','modified','dependencies','installing'):
                    state = outcome['status']
                    started = outcome.get('started')
                    if state == 'installing' and (type(started) is not int or not 0 <= time.time() - started <= 300):
                        state = 'failed'
                    if self.state == 'installing' and state != 'installing':
                        self.state = state
            number = self.release.number if self.release else None
            if self.auto and not number and state in ('idle','updated'):
                try:
                    cached = self.prefs.get('available')
                    if version(cached) > version(self.number):
                        number, state = cached, 'cached'
                except ValueError:
                    pass
            if self.blocked and state == 'available':
                state = 'busy'
            return dict(current=self.number, state=state, latest=number, auto=self.auto,
                        notify=state in ('available','cached') and number != self.prefs.get('dismissed'),
                        installable=self.installable, checked=self.prefs.get('last', 0))

    def command(self, data, busy):
        with self.lock:
            if self.snapshot()['state'] == 'installing':
                return self.snapshot()
            if data == {'action':'check'}:
                if self.state != 'checking':
                    self.prefs.pop('dismissed', None)
                    self.check()
            elif set(data) == {'auto'} and type(data['auto']) is bool:
                self.prefs['auto'] = data['auto']
                self.save()
                self.auto = data['auto']
                if self.auto:
                    self.schedule()
            elif data == {'action':'later'}:
                self.prefs['dismissed'] = self.snapshot()['latest']
                self.save()
            elif (self.installable and self.state == 'available' and self.release and
                  data == {'action':'install','version':self.release.number,'confirmed':True}
                  and data.get('confirmed') is True):
                if busy():
                    self.blocked = True
                    return self.snapshot()
                write_json(self.result, {'status':'installing','started':int(time.time())})
                try:
                    launch(self.release)
                    self.state = 'installing'
                except OSError:
                    write_json(self.result, {'status':'failed'})
                    raise
            else:
                raise ValueError('invalid update request')
            return self.snapshot()
