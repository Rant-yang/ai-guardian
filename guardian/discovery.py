"""Bounded read-only discovery. Never run a discovered executable or read chat history."""
import os
from pathlib import Path
import shutil
from .client_catalog import CLIENTS
from .adapter_registry import available, target
from .discovery_paths import install_directories, fixed_drives, extra_directories, client_directories
from .adapter_contracts import capabilities, native_adapter
from .installation_identity import configuration_scope, identity


def scan(home=None, environ=None, which=None, *, folder=None, drives=None):
    if drives is None:
        drives=fixed_drives() if environ is None or folder is not None else ()
    additional=extra_directories(drives,folder)
    home=Path(home) if home else Path.home()
    env=os.environ if environ is None else environ
    resolve=(lambda command:shutil.which(command,path=env.get('PATH',env.get('Path','')))) if which is None else which
    directories,scan_warnings,local=install_directories(home,env)
    existing=[]
    for source,path in directories:
        try:
            if path.is_dir():existing.append((source,path))
        except OSError:
            scan_warnings.append(source+' 入口目录不可读取')
    rows=[]
    for spec in CLIENTS:
        client,name,config,coverage=spec.id,spec.name,spec.config,spec.coverage
        candidates={};limited=bool(scan_warnings)
        locations=[*existing,*client_directories(additional,spec)]
        for command in (spec.command,*spec.aliases):
            try:entry=resolve(command)
            except (OSError,ValueError):entry=None;limited=True
            if entry:candidates.setdefault(Path(entry),('PATH',command))
            for source,directory in locations:
                for suffix in ('.cmd','.exe','.bat','.ps1',''):
                    path=directory/(command+suffix)
                    if source=='指定目录':candidates[path]=(source,command)
                    else:candidates.setdefault(path,(source,command))
        if client=='antigravity':
            for root in dict.fromkeys((local, home/'AppData/Local')):
                for app in ('Antigravity', 'Antigravity IDE', 'Google Antigravity'):
                    directory=root/'Programs'/app
                    for binary in (app+'.exe','Antigravity.exe','bin/antigravity.cmd','bin/agy.cmd','bin/agy.exe'):
                        candidates.setdefault(directory/binary,('desktop-install',Path(binary).stem))
        if client=='ollama':candidates.setdefault(local/'Programs/Ollama/ollama.exe',('desktop-install','ollama'))
        configs=[home/config] if config else []
        scopes=[];target_error=False
        if available(spec):
            try:
                destination=target(client,home,env)
                scopes=[configuration_scope(client,destination)]
                configs=[destination]
                if client=='codex':configs=[destination.with_name('config.toml'),destination]
                if client=='pi':configs=[destination.parent.parent/'settings.json',destination]
                if client=='opencode':
                    root=destination.parent.parent
                    configs=[root/'opencode.json',root/'opencode.jsonc',destination]
            except ValueError:target_error=True;limited=True;configs=[]
        def present(path,directory=False):
            nonlocal limited
            try:return path.is_dir() if directory else path.is_file()
            except (OSError,ValueError):limited=True;return False
        evidence=[dict(path=str(p),source=source,command=command,candidate_id=identity(client,p,kind='executable')) for p,(source,command) in candidates.items() if present(p)]
        found=[item['path'] for item in evidence]
        hints=[str(p) for p in configs if present(p,client=='ollama')]
        if client=='antigravity' and not target_error:
            # .gemini and its config folder alone are not evidence of Antigravity.
            hints.extend(str(home/'.gemini'/name) for name in ('antigravity','antigravity-cli','antigravity-ide')
                         if present(home/'.gemini'/name,True))
        rows.append(dict(id=client,name=name,kind=spec.kind,
            integration_available=available(spec) and not target_error,adapter=spec.adapter or None,discovery_evidence=evidence,
            configuration_scopes=scopes,capabilities=capabilities(native_adapter(client)),
            configuration_source=spec.config_root_env if spec.config_root_env and env.get(spec.config_root_env) else 'default',
            integration_state='config_error' if target_error else 'adapter_available' if available(spec) else 'model_only' if spec.kind=='model' else 'not_implemented',
            detected=bool(found),paths=found,config_present=bool(hints),config_paths=hints,scan_limited=limited,
            state='found' if found else 'config_only' if hints else 'unreadable' if limited else 'not_found',
            coverage=coverage,native_connected=False,
            note='只发现安装线索，未执行客户端、未验证版本和接入。'+(' 部分候选位置不可读取，结果可能不完整。' if limited else '')))
    rows.append(dict(id='codex-desktop',name='Codex 桌面端',state='manual_verification',
        integration_available=False,integration_state='manual_verification',
        detected=False,paths=[],native_connected=False,coverage='需独立验证桌面运行时；CLI 检测结果不代表桌面接入。'))
    return dict(read_only=True,external_config_writes=False,clients=rows,scan_warnings=scan_warnings,
                folder_matches=sum(any(item['source']=='指定目录' for item in row.get('discovery_evidence',[])) for row in rows),
                message='检查 PATH、包管理器和本地固定盘常见目录，不遍历整盘。只识别入口，不执行程序、不修改配置。发现后仍需接入和验证。')
