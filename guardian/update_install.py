"""Windows release updater. Only managed files change, with a verified old copy."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import zipfile

from scripts.package_preview import relative, verify
from .config_files import check_path
from .service_lease import ServiceLease
from .updates import ROOT, current, latest, packaged, version, write_json

INVENTORY = 'BUNDLE_MANIFEST.json'
VERSION = 'guardian/VERSION.txt'
PREVIEWS = {
    'f08701b033d1444c9cf06940c75c1d0561baa0d68616a120edf3ea68cab42387': '0.6.0',
    '92db0ed25b31f956295c3ab473cc1201afcb45097902ec8dbf5b9de319c9e3b1': '0.7.0',
}


class Stop(Exception):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe(name):
    path = relative(name)
    if any(not re.fullmatch(r'[A-Za-z0-9_.-]+', p) or p.endswith('.') or
           p.split('.')[0].upper() in {'CON','PRN','NUL','AUX',*[f'{s}{n}' for s in ('COM','LPT') for n in range(10)]}
           for p in path.parts):
        raise Stop('modified')
    return name


def installed(root):
    if root != root.resolve() or str(root).startswith('\\\\') or not packaged(root):
        raise Stop('modified')
    raw = check_path(root/INVENTORY).read_bytes()
    manifest = json.loads(raw)
    if manifest['schema'] != 'guardian-local-preview-v1' or len(manifest['files']) > 300:
        raise Stop('modified')
    files = {INVENTORY: raw}
    seen = {INVENTORY.casefold()}
    for entry in manifest['files']:
        name = safe(entry['path'])
        if name.casefold() in seen:
            raise Stop('modified')
        seen.add(name.casefold())
        path = check_path(root/name)
        if not path.is_file() or sha(data := path.read_bytes()) != entry['sha256']:
            raise Stop('modified')
        files[name] = data
    return files


def unpack(data):
    verify(data)
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        return {safe(name): bundle.read(name) for name in bundle.namelist()}


def identify(files):
    if VERSION in files:
        value = files[VERSION].decode('ascii').strip()
        version(value)
        return value
    number = PREVIEWS.get(sha(files[INVENTORY]))
    if not number:
        raise Stop('modified')
    return number


def plan(root, target, advertised):
    before = installed(root)
    if identify(target) != advertised or version(advertised) <= version(identify(before)):
        raise Stop('modified')
    for required in ('scripts/start-background.ps1','scripts/stop-background.ps1',
                     'guardian/server.py','guardian/update_install.py','Guardian.vbs','Update.cmd'):
        if required not in target:
            raise Stop('modified')
    if before['requirements-desktop.txt'].splitlines() != target['requirements-desktop.txt'].splitlines():
        raise Stop('dependencies')
    for name in target.keys() - before.keys():
        if check_path(root/name).exists():
            raise Stop('modified')
    changed = sorted(k for k in before.keys() | target.keys() if before.get(k) != target.get(k))
    changed.remove(INVENTORY)
    changed.append(INVENTORY)
    return before, changed


def replace(path, expected, content):
    check_path(path)
    if (path.read_bytes() if path.exists() else None) != expected:
        raise Stop('modified')
    if content is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    check_path(path)
    temp = path.with_name('.guardian-'+secrets.token_hex(12)+'.tmp')
    with temp.open('xb') as stream:
        stream.write(content)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def service(root, action):
    script = root/'scripts'/f'{action}-background.ps1'
    args = ['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(script)]
    if action == 'stop' and (root/VERSION).exists():
        args.append('-ForUpdate')
    subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, check=True, timeout=65,
                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def upgrade(root, target, advertised, control=service):
    """Keep the service alive throughout download, inventory checks and backup."""
    local = root/'.local'
    check_path(local)
    area = check_path(local/'updates')
    area.mkdir(parents=True, exist_ok=True)
    with ServiceLease(area):
        before, changed = plan(root, target, advertised)
        backup = area/(identify(before)+'-'+secrets.token_hex(6))
        backup.mkdir()
        for name in changed:
            if name in before:
                path = backup/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(before[name])
                if path.read_bytes() != before[name]:
                    raise Stop('failed')
        write_json(backup/'changes.json', {'version':advertised, 'files':changed})
        try:
            control(root, 'stop')
        except (subprocess.SubprocessError, OSError):
            raise Stop('busy') from None
        applied = []
        starting = False
        try:
            with ServiceLease(local):
                if installed(root) != before:
                    raise Stop('modified')
                for name in changed:
                    replace(root/name, before.get(name), target.get(name))
                    applied.append(name)
                if installed(root) != target:
                    raise Stop('failed')
            starting = True
            control(root, 'start')
        except Exception:
            try:
                if starting:
                    control(root, 'stop')
                with ServiceLease(local):
                    for name in reversed(applied):
                        replace(root/name, target.get(name), before.get(name))
                control(root, 'start')
            except Exception:
                raise Stop('recovery') from None
            raise Stop('restored') from None
        return backup


MESSAGES = {
    'modified':'安装目录或版本不匹配，或文件有改动。请保留原目录并核对。',
    'busy':'无法安全停止本次服务，请先完成任务和审批，稍后再试。',
    'dependencies':'桌面依赖有变化，需要手动升级，请查看维护说明。',
    'updated':'更新完成，已启动后台。重新打开控制台和悬浮球即可。',
    'restored':'更新未完成，已恢复旧版程序并启动后台。',
    'recovery':'未能确认恢复。请保留安装目录和 .local/updates 下的备份。',
    'failed':'更新未完成，请核对网络、发布包和安装目录。'
}


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--confirmed', nargs=2)
    group.add_argument('--previous',type=Path)
    options = parser.parse_args()
    root = ROOT
    result = 'failed'
    try:
        if options.previous:
            root = options.previous.absolute()
            if root == ROOT or root.is_relative_to(ROOT) or ROOT.is_relative_to(root):
                raise Stop('modified')
            target = installed(ROOT)
            number = current(ROOT)
            old = identify(installed(root))
        else:
            if not packaged(ROOT):
                raise Stop('modified')
            old = current(ROOT)
            release = latest()
            if version(release.number) <= version(old):
                if options.confirmed:
                    raise Stop('modified')
                print('已经是最新版本。')
                return 0
            if options.confirmed and options.confirmed != [release.number,release.digest]:
                raise Stop('failed')
            number = release.number
        if not options.confirmed:
            print(f'{root}\nAI Guardian  {old}  →  {number}')
            print('请先结束任务和审批，关闭悬浮球。更新会短暂停止后台，保留接入和本机记录。')
            if input('输入 Y 确认更新，其他输入取消  ').strip().upper() != 'Y':
                return 0
        if not options.previous:
            target = unpack(release.download())
        upgrade(root, target, number)
        result = 'updated'
    except Stop as exc:
        result = str(exc)
    except Exception:
        result = 'failed'
    if options.confirmed or result == 'updated':
        write_json(root/'.local/update-result.json', {'status':result})
    print(MESSAGES[result])
    return 0 if result == 'updated' else 1


if __name__ == '__main__':
    sys.exit(main())
