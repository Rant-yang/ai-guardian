"""Atomic, local mode settings, also readable by adapters during service outages."""
import json
import os
from pathlib import Path
import threading
from .adapter_contracts import mode_adapters

CLIENTS = mode_adapters()
MODES = ('observe', 'critical', 'protect')


class Policy:
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.lock = threading.RLock()
        self.modes = {}
        if self.path and self.path.exists():
            self.modes = json.loads(self.path.read_text(encoding='utf-8'))
            # Installed hooks understand two offline modes. Keep the per-client
            # fallback readable by older hooks, with the online choice in the
            # same atomic write. A stopped companion must not freeze daily work.
            if not isinstance(self.modes,dict):raise ValueError('Invalid persisted modes')
            critical=self.modes.pop('_critical',[])
            if (any(k not in CLIENTS or v not in ('observe','protect') for k,v in self.modes.items())
                    or not isinstance(critical,list)
                    or any(k not in CLIENTS or self.modes.get(k)!='observe' for k in critical)):
                raise ValueError('Invalid persisted modes')
            for client in critical:self.modes[client]='critical'
        elif self.path:
            for client in CLIENTS:self.set(client,'observe')

    def snapshot(self):
        with self.lock:
            return {client:self.modes.get(client,'observe') for client in CLIENTS}

    def resolve(self, client, fallback):
        with self.lock:
            if fallback not in ('observe','protect'):raise ValueError('Invalid adapter fallback')
            return self.modes.get(client, fallback)

    def set(self, client, mode):
        if client not in CLIENTS or mode not in MODES:
            raise ValueError('Unsupported mode or client')
        with self.lock:
            updated = {**self.modes,client:mode}
            if self.path:
                self.path.parent.mkdir(parents=True,exist_ok=True)
                temp=self.path.with_suffix('.tmp')
                stored={k:('observe' if v=='critical' else v) for k,v in updated.items()}
                critical=sorted(k for k,v in updated.items() if v=='critical')
                if critical:stored['_critical']=critical
                temp.write_text(json.dumps(stored),encoding='utf-8')
                os.replace(temp,self.path)
            self.modes=updated
            return self.snapshot()
