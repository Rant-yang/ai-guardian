"""Register one Cordis patch. Do not reserialize unrelated YAML or load it as code."""
import json
from pathlib import Path
from .config_files import check_path
from .integrations import atomic_change

PLUGIN = Path(__file__).resolve().parents[1] / 'integrations/dsh/guardian.mjs'
MARKER = 'ai-guardian-local-dsh'


def manage(path, action):
    if action not in ('install','uninstall','status'):
        raise ValueError('Unsupported action')
    check_path(path)
    original = path.read_bytes() if path.exists() else None
    raw = (original or b'').decode('utf-8-sig')
    bom = b'\xef\xbb\xbf' if original and original.startswith(b'\xef\xbb\xbf') else b''
    newline = '\r\n' if '\r\n' in raw else '\n'
    entry = {'insert':[{'id':MARKER,'name':PLUGIN.as_posix()}]}
    line = '- ' + json.dumps(entry, ensure_ascii=False)
    lines = raw.splitlines(keepends=True)
    owned = [i for i,s in enumerate(lines) if s.rstrip('\r\n')==line]
    installed = len(owned)==1 and raw.count(MARKER)==1
    # Accept only a top-level block sequence or the empty list. Never splice
    # inside a document stream, a flow collection, or an unfamiliar config.
    statements = [s for s in lines if s.strip() and not s.lstrip().startswith('#')]
    empty = len(statements)==1 and statements[0].strip()=='[]'
    conflict = (MARKER in raw and not installed or
                any(s.startswith(('---','...','%')) for s in statements) or
                bool(statements and not empty and not statements[0].startswith('- ')))
    if action=='status':
        return dict(installed=installed,conflict=conflict,
                    warnings=['用户级补丁影响加载该层的 DSH 配置。仅监督经过工具管线的调用，需重启 DSH 服务。'])
    if conflict or (action=='install' and not PLUGIN.is_file()):
        raise ValueError('无法安全合并 Cordis 配置，请核对用户补丁或插件路径')
    if action=='install' and not installed:
        if empty:
            lines[lines.index(statements[0])] = line + newline
        else:
            lines.insert(0,line + newline)
    elif action=='uninstall' and installed:
        index=owned[0]
        lines.pop(index)
        if len(statements)==1:
            lines.insert(index,'[]'+newline)
    else:
        return dict(installed=installed)
    atomic_change(path,original,bom+''.join(lines).encode('utf-8'))
    return dict(installed=action=='install',restart_required=True)
