import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from urllib.error import HTTPError
from urllib.request import Request

from guardian import updates as u
from guardian import update_install as installer
from scripts.package_preview import build


def metadata(version='0.9.0', raw=b'archive'):
    release = u.Release(version, hashlib.sha256(raw).hexdigest(), len(raw))
    return dict(draft=False, prerelease=False, tag_name='v'+version, assets=[
        dict(name=u.ASSET, state='uploaded', size=release.size, digest='sha256:'+release.digest,
             browser_download_url=release.url)])


class UpdateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root/'.local'
        self.data.mkdir()
        (self.root/'guardian').mkdir()
        (self.root/installer.VERSION).write_text('0.8.0')
        self.manager = u.Updates(self.root, self.data)
        self.addCleanup(self.manager.stop.set)

    def test_release_selection_download_and_integrity(self):
        self.assertGreater(u.version('0.10.0'),u.version('0.9.9'))
        for v in ['0.9','1.0.0-beta','1.0.0/path','0.09.0','1.2.３']:
            with self.assertRaises(ValueError): u.version(v)
        for field, value in [('prerelease',True),('draft',True),('tag_name','v1.2.3/other')]:
            with patch.object(u,'fetch',return_value=json.dumps({**metadata(),field:value})):
                with self.assertRaises(ValueError):u.latest()
        for field,value in [('browser_download_url','https://example.com/file.zip'),('size',u.MAX_PACKAGE+1),
                            ('digest',''),('name','other.zip'),('state','new')]:
            data=metadata()
            data['assets'][0][field]=value
            with patch.object(u,'fetch',return_value=json.dumps(data)):
                with self.assertRaises(ValueError):u.latest()
        with patch.object(u,'fetch',side_effect=[json.dumps(metadata()),b'archive',b'changed']):
            release=u.latest()
            self.assertEqual(release.download(),b'archive')
            with self.assertRaises(ValueError):release.download()
        for url in ['http://objects.githubusercontent.com/x','https://objects.githubusercontent.com.example.com/x',
                    'http://127.0.0.1:8765/api/health','https://other@objects.githubusercontent.com/x']:
            with self.assertRaises(ValueError):
                u.ReleaseRedirect().redirect_request(Request(release.url),None,302,'',{},url)

    def test_manual_check_authored_release_and_cached_preferences(self):
        m=self.manager
        with patch.object(u,'fetch',return_value=json.dumps(metadata())) as fetch:
            m.start()
            self.assertFalse(m.snapshot()['auto'])
            fetch.assert_not_called()
            m.command({'action':'check'},lambda:False)
            m.worker.join(2)
            self.assertTrue(m.snapshot()['notify'])
            fetch.assert_called_once_with(u.LATEST,512_000)
            self.assertFalse(m.snapshot()['installable'])
            m.command({'auto':True},lambda:False)
            self.assertTrue(u.Updates(self.root,self.data).snapshot()['notify'])
            self.assertFalse(m.command({'action':'later'},lambda:False)['notify'])
            self.assertFalse(u.Updates(self.root,self.data).snapshot()['notify'])
            self.assertFalse(m.command({'auto':False},lambda:False)['auto'])
            self.assertEqual(fetch.call_count,1)

    def test_unavailable_is_not_latest(self):
        for failure, state in [(OSError(),'offline'),(HTTPError(u.LATEST,404,'missing',{},None),'no_release'),
                               (ValueError(),'invalid')]:
            with patch.object(u,'latest',side_effect=failure):
                self.manager.command({'action':'check'}, lambda:False)
                self.manager.worker.join(2)
                self.assertEqual(self.manager.snapshot()['state'],state)

    def test_no_implicit_install_and_exact_confirmation(self):
        m=self.manager
        m.installable=True
        m.result=self.data/'update-result.json'
        with patch.object(u,'fetch',return_value=json.dumps(metadata())),patch.object(u,'launch') as launch:
            m.command({'action':'check'},lambda:False)
            m.worker.join(2)
            valid=dict(action='install',version='0.9.0',confirmed=True)
            for change in ({'version':'0.8.9'},{'confirmed':1},{'confirmed':False},{'url':'other'}):
                with self.assertRaises(ValueError):m.command({**valid,**change},lambda:False)
            self.assertEqual(m.command(valid,lambda:True)['state'],'busy')
            launch.assert_not_called()
            self.assertEqual(m.command(valid,lambda:False)['state'],'installing')
            m.command(valid,lambda:False)
            launch.assert_called_once_with(m.release)
            u.write_json(m.result,dict(status='restored'))
            self.assertEqual(m.snapshot()['state'],'restored')

    def fixture(self, number):
        names=[installer.VERSION,'guardian/server.py','guardian/update_install.py','Guardian.vbs','Update.cmd',
               'scripts/start-background.ps1','scripts/stop-background.ps1','requirements-desktop.txt',
               'packaging/preview-files.json', 'old.txt' if number=='0.8.0' else 'new.txt']
        files={k:b'' for k in names}
        files[installer.VERSION]=number.encode()
        files['guardian/server.py']=b'# '+number.encode()
        files['packaging/preview-files.json']=json.dumps(names).encode()
        files[installer.INVENTORY]=json.dumps(dict(schema='guardian-local-preview-v1',public_release_ready=False,
            files=[dict(path=k,sha256=installer.sha(v),bytes=len(v)) for k,v in files.items()])).encode()
        return files

    def install_fixture(self):
        files=self.fixture('0.8.0')
        for name,value in files.items():
            path=self.root/name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(value)
        (self.data/'events.sqlite3').write_bytes(b'user-data')
        return files

    def test_restore_intact_and_install_preserves_state(self):
        old=self.install_fixture()
        new=self.fixture('0.9.0')
        actions=[]
        def fail(root,action):
            actions.append(action)
            if action=='start' and u.current(root)=='0.9.0':
                raise OSError('startup failed')
        with self.assertRaisesRegex(installer.Stop,'restored'):
            installer.upgrade(self.root,new,'0.9.0',fail)
        self.assertEqual(installer.installed(self.root),old)
        self.assertFalse((self.root/'new.txt').exists())
        self.assertEqual(actions,['stop','start','stop','start'])
        backup=installer.upgrade(self.root,new,'0.9.0',Mock())
        self.assertEqual(installer.installed(self.root),new)
        self.assertFalse((self.root/'old.txt').exists())
        self.assertEqual((backup/'old.txt').read_bytes(),b'')
        self.assertEqual((self.data/'events.sqlite3').read_bytes(),b'user-data')
        self.assertFalse((backup/'.local').exists())

    def test_preflight_edit_collision_rollback_and_downgrade(self):
        old=self.install_fixture()
        new=self.fixture('0.9.0')
        service=Mock()
        for target in [old,{**new,'requirements-desktop.txt':b'new dependency'}]:
            with self.assertRaises(installer.Stop):installer.upgrade(self.root,target,installer.identify(target),service)
        for name in ('guardian/server.py','new.txt','.git'):
            path=self.root/name
            path.write_text('local changes')
            with self.assertRaises(installer.Stop):installer.upgrade(self.root,new,'0.9.0',service)
            self.assertEqual(path.read_text(),'local changes')
            if name in old:path.write_bytes(old[name])
            else:path.unlink()
        service.assert_not_called()
        original=installer.replace
        def locked(path,before,after):
            if path.name=='new.txt':raise PermissionError()
            original(path,before,after)
        with patch.object(installer,'replace',locked),self.assertRaisesRegex(installer.Stop,'restored'):
            installer.upgrade(self.root,new,'0.9.0',service)
        self.assertEqual(installer.installed(self.root),old)

    def test_unsafe_and_runtime_paths_never_updated(self):
        for name in ('../external.py','C:/elsewhere.py','.local/events.txt','.venv/python.py',
                     'guardian/CON.txt','guardian/file./x.py','guardian/x.py:other'):
            with self.assertRaises((ValueError,installer.Stop)):installer.safe(name)
        source=installer.unpack(build()[0])
        self.assertEqual(installer.identify(source),u.current(u.ROOT))
