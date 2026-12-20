"""Antigravity's native named groups, separate from Gemini CLI settings."""
import json
import os
from pathlib import Path
import shlex
import sys

from .config_files import check_path
from .integrations import LOCK, ROOT, atomic_change

GROUP = 'ai-guardian'


def definition():
    args = [sys.executable, '-I', '-S', str(ROOT / 'guardian/antigravity_hook.py')]
    if os.name == 'nt':
        # cmd.exe /c strips a leading pair of quotes in multi-path commands.
        if any(c in arg for arg in args for c in '"%!\r\n^'):
            raise ValueError('安装路径含有 Windows 命令解释器特殊字符')
        command = f'call "{args[0]}" -I -S "{args[-1]}"'
    else:
        command = shlex.join(args)
    return {event: [{'matcher': '.*', 'hooks': [
        {'type': 'command', 'command': command, 'timeout': 5}]}]
        for event in ('PreToolUse', 'PostToolUse')}


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError('Antigravity 配置含重复字段')
    return data


def manage(path, action):
    with LOCK:
        check_path(path)
        before = path.read_bytes() if path.exists() else None
        data = {} if before is None else json.loads(before.decode('utf-8-sig'), object_pairs_hook=unique)
        if not isinstance(data, dict) or any(not isinstance(group, dict) for group in data.values()):
            raise ValueError('Antigravity 配置必须为命名分组')
        if any('antigravity_hook.py' in json.dumps(group) for key, group in data.items() if key != GROUP):
            raise ValueError('其他分组已有 Guardian 入口，请先核对')
        if 'hooks' in data and any(isinstance(v, list) for v in data['hooks'].values()):
            raise ValueError('无法区分可移植 Hooks 与原生配置，请先核对')
        expected = definition()
        current = data.get(GROUP, {})
        enabled = current.get('enabled', True)
        installed = (type(enabled) is bool and
                     {k: v for k, v in current.items() if k != 'enabled'} == expected)
        conflict = GROUP in data and not installed
        if action == 'status':
            return dict(installed=installed, conflict=conflict or (installed and not enabled),
                        hooks_disabled=installed and not enabled,
                        configuration_issues=['ai-guardian:disabled'] if installed and not enabled else [])
        if conflict:
            raise ValueError('已有同名或经过修改的 Antigravity 钩子，未改动')
        if action == 'install' and not installed:
            data[GROUP] = expected
        elif action == 'uninstall' and installed:
            del data[GROUP]
        else:
            return dict(installed=installed, restart_required=False)
        encoded = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
        atomic_change(path, before, encoded.encode('utf-8'))
        return dict(installed=action == 'install', restart_required=True)
