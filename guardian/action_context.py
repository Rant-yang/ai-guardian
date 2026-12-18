"""Short-lived dashboard hints from existing tool events. No transcript access."""
from collections import OrderedDict
import hashlib
import re
import threading
import time


def directory_name(value):
    if not isinstance(value,str) or not re.match(r'^(?:[A-Za-z]:[\\/]|/(?!/))',value):
        return None
    parts=value.replace('\\','/').rstrip('/').split('/')
    leaf=parts[-1]
    if len(parts)<2 or not re.fullmatch(r'[\w][\w .-]{0,47}',leaf):return None
    if parts[-2].lower() in ('home','users','documents and settings'):return None
    if re.search(r'(?i)(secret|passwd|password|token|credential|api[._ -]?key|^sk-|[a-z0-9]{25}|\d{10})',leaf):
        return None
    return leaf


class ActionContext:
    """Per-event, never 'last prompt in this session'. Not an approval input."""
    def __init__(self):
        self.rows=OrderedDict()
        self.lock=threading.Lock()

    def remember(self,event,payload):
        if event['is_demo']:return
        data={}
        name=directory_name(payload.get('cwd'))
        if name:data['directory']=name
        for key in ('turn_id','prompt_id'):
            value=payload.get(key)
            if isinstance(value,str) and 0<len(value)<=200 and value.strip():
                parts=(event['source_adapter'],event['session_id'],key,value)
                data['group']=hashlib.sha256(repr(parts).encode('utf8','backslashreplace')).hexdigest()[:16]
                data['kind']=key
                break
        with self.lock:
            self.rows.setdefault(event['event_id'],(time.monotonic()+86400,data))
            while len(self.rows)>2000:self.rows.popitem(last=False)

    def attach(self,events):
        with self.lock:
            now=time.monotonic()
            while self.rows and next(iter(self.rows.values()))[0]<=now:self.rows.popitem(last=False)
            for event in events:
                entry=self.rows.get(event['event_id'])
                if entry and entry[1]:event['source_context']=entry[1].copy()

    def forget(self,ids):
        with self.lock:
            for identity in ids:self.rows.pop(identity,None)
