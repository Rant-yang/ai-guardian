"""Bounded install-directory discovery; no subprocesses, scripts or config reads."""
import os
import stat
from itertools import islice
from pathlib import Path


def fixed_drives():
    """Only ask Windows for local fixed volumes. Never enumerate network shares."""
    if os.name != 'nt':
        return ()
    import ctypes
    api=ctypes.windll.kernel32
    mask=api.GetLogicalDrives()
    return tuple(Path(f'{chr(65+i)}:/') for i in range(26)
                 if mask & (1<<i) and api.GetDriveTypeW(f'{chr(65+i)}:\\')==3)


def plain_directory(path):
    try:
        info=path.lstat()
        return stat.S_ISDIR(info.st_mode) and not (
            getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',1024))
    except OSError:
        return False


def extra_directories(drives, folder=None):
    """Visit only known locations or an explicitly selected local directory."""
    result=[]
    for drive in drives:
        for name in ('bin','npm','npm-global','nodejs','Tools','Apps','Programs','Program Files','Program Files (x86)'):
            base=drive/name
            if plain_directory(base):
                result.append(('本地安装目录',base))
    if folder is not None:
        if not isinstance(folder,str) or not 0<len(folder)<=1024 or any(ord(c)<32 for c in folder):
            raise ValueError('invalid folder')
        base=Path(folder)
        if (not base.is_absolute() or '..' in base.parts or base==Path(base.anchor)
                or (os.name=='nt' and (not any(base.is_relative_to(d) for d in drives) or ':' in str(base)[2:]))):
            raise ValueError('expected local folder')
        if any(not plain_directory(p) for p in reversed((base,*base.parents))):
            raise ValueError('missing or linked folder')
        result.append(('指定目录',base))
        if plain_directory(base/'bin'):
            result.append(('指定目录',base/'bin'))
        if plain_directory(base/'node_modules') and plain_directory(base/'node_modules/.bin'):
            result.append(('指定目录',base/'node_modules/.bin'))
    return result


def client_directories(bases, spec):
    """Check only the candidate's own subfolders, not unrelated product directories."""
    names=dict.fromkeys((spec.command,*spec.aliases,spec.name,spec.id))
    for source,base in bases:
        yield source,base
        if source=='指定目录':
            continue
        for name in names:
            app=base/name
            if not plain_directory(app):
                continue
            yield source,app
            if plain_directory(app/'bin'):
                yield source,app/'bin'
            if plain_directory(app/'node_modules') and plain_directory(app/'node_modules/.bin'):
                yield source,app/'node_modules/.bin'


def install_directories(home, env):
    warnings=[]
    def root(key, fallback):
        value=env.get(key)
        if not value:return fallback
        candidate=Path(value)
        if not candidate.is_absolute():
            warnings.append(key+' 为相对路径，未使用')
            return fallback
        return candidate
    roaming=root('APPDATA',home/'AppData/Roaming')
    local=root('LOCALAPPDATA',home/'AppData/Local')
    dirs=[('npm',roaming/'npm'),('npm',home/'AppData/Roaming/npm'),
          ('user-bin',home/'.local/bin'),('pnpm',root('PNPM_HOME',local/'pnpm')),
          ('pnpm',home/'.local/share/pnpm'),('pnpm',home/'Library/pnpm'),
          ('bun',root('BUN_INSTALL',home/'.bun')/'bin'),
          ('volta',root('VOLTA_HOME',home/'.volta')/'bin'),
          ('asdf',home/'.asdf/shims'),('mise',home/'.local/share/mise/shims'),
          ('yarn',local/'Yarn/bin'),('yarn',home/'.yarn/bin')]
    for key in ('NPM_CONFIG_PREFIX','npm_config_prefix'):
        if env.get(key):
            prefix=root(key,roaming/'npm')
            dirs.extend([('npm',prefix),('npm',prefix/'bin')])
    # Single-level, capped enumeration. Do not walk package caches or projects.
    versions=[('nvm',home/'.nvm/versions/node',True),
              ('nvm',root('NVM_HOME',roaming/'nvm'),False)]
    for source,parent,bin_child in versions:
        try:
            if not parent.is_dir():continue
            with os.scandir(parent) as entries:
                children=list(islice(entries,33))
            if len(children)>32:warnings.append(source+' 版本目录超过扫描上限')
            for entry in sorted(children[:32],key=lambda entry:entry.name):
                if entry.name.startswith('v') and entry.is_dir(follow_symlinks=False):
                    dirs.append((source,Path(entry.path)/'bin' if bin_child else Path(entry.path)))
        except (OSError,ValueError):warnings.append(source+' 版本目录不可读取')
    return list(dict.fromkeys(dirs)),warnings,local
