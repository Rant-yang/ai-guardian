"""Optional Windows sign-in registration for this user's existing overlay launcher."""
import os
from pathlib import Path
import threading

_NAME = 'AI Guardian'
_RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'
_lock = threading.Lock()


def _windows_script_host():
    import ctypes
    buf = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetSystemDirectoryW(buf, len(buf))
    if not 0 < length < len(buf):
        raise OSError('System directory unavailable')
    return Path(buf.value) / 'wscript.exe'


class LoginStart:
    def __init__(self, root, *, registry=None, host=None):
        self.root = Path(root)
        self.launcher = self.root / 'Guardian-Overlay.vbs'
        self.host = host
        if registry is None and os.name == 'nt':
            import winreg as registry
        self.reg = registry

    def _get(self, key, command):
        try:
            value, kind = self.reg.QueryValueEx(key, _NAME)
        except FileNotFoundError:
            return 'off'
        if kind != self.reg.REG_SZ or value != command:
            return 'conflict'
        return 'on'

    def state(self, enabled=None):
        """Read by default. Only explicit booleans can change the fixed value."""
        if enabled is not None and type(enabled) is not bool:
            raise ValueError('Expected a boolean')
        if self.reg is None:
            return 'unsupported'
        try:
            host = self.host or _windows_script_host()
            command = f'"{host}" "{self.launcher}"'
            valid = (len(command.encode('utf-16-le')) <= 518 and
                     self.root.is_absolute() and not str(self.root).startswith('\\\\') and
                     host.is_file() and self.launcher.is_file() and
                     not self.launcher.is_symlink() and self.launcher.resolve() == self.launcher)
            reg = self.reg
            with _lock:
                access = reg.KEY_QUERY_VALUE
                if enabled is not None:
                    access |= reg.KEY_SET_VALUE
                try:
                    key = reg.OpenKey(reg.HKEY_CURRENT_USER, _RUN, 0, access)
                except FileNotFoundError:
                    if not enabled or not valid:
                        return 'off' if valid else 'unavailable'
                    key = reg.CreateKeyEx(reg.HKEY_CURRENT_USER, _RUN, 0, access)
                with key:
                    status = self._get(key, command)
                    if status == 'conflict':
                        return status
                    if status == 'off' and not valid:
                        return 'unavailable'
                    if enabled is None or enabled == (status == 'on'):
                        return status
                    if enabled:
                        reg.SetValueEx(key, _NAME, 0, reg.REG_SZ, command)
                    else:
                        reg.DeleteValue(key, _NAME)
                    return self._get(key, command)
        except (OSError, RuntimeError, ValueError):
            return 'unavailable'
