import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock
from guardian.login_start import LoginStart, _NAME, _RUN


class LoginTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve() / '中文 目录'
        root.mkdir()
        host = root / 'wscript.exe'
        host.touch()
        reg = self.reg = MagicMock()
        reg.KEY_QUERY_VALUE, reg.KEY_SET_VALUE, reg.REG_SZ = 1, 2, 1
        self.values = {}
        def read(key, name):
            if name not in self.values:
                raise FileNotFoundError
            return self.values[name]
        reg.QueryValueEx.side_effect = read
        reg.SetValueEx.side_effect = lambda key,n,_,kind,v: self.values.update({n:(v,kind)})
        reg.DeleteValue.side_effect = lambda key,n:self.values.pop(n)
        self.setting = LoginStart(root, registry=reg, host=host)
        self.setting.launcher.touch()

    def test_read_only_default_and_idempotent_toggle(self):
        s = self.setting
        self.assertEqual(s.state(), 'off')
        self.reg.OpenKey.assert_called_once_with(self.reg.HKEY_CURRENT_USER,_RUN,0,1)
        self.reg.SetValueEx.assert_not_called()
        self.assertEqual(s.state(True), 'on')
        self.assertEqual(s.state(True), 'on')
        self.reg.SetValueEx.assert_called_once()
        self.assertEqual(self.values[_NAME], (f'"{s.host}" "{s.launcher}"', 1))
        self.assertEqual(s.state(), 'on')
        self.assertEqual(s.state(False), 'off')
        self.assertEqual(s.state(False), 'off')
        self.reg.DeleteValue.assert_called_once()

    def test_foreign_installation_is_preserved(self):
        self.values[_NAME] = ('other install', 1)
        for val in (None,True,False):
            self.assertEqual(self.setting.state(val),'conflict')
        self.reg.SetValueEx.assert_not_called()
        self.reg.DeleteValue.assert_not_called()

    def test_missing_key_and_missing_launcher(self):
        self.reg.OpenKey.side_effect = FileNotFoundError
        self.assertEqual(self.setting.state(), 'off')
        self.assertEqual(self.setting.state(False), 'off')
        self.reg.CreateKeyEx.assert_not_called()
        self.assertEqual(self.setting.state(True),'on')
        self.reg.CreateKeyEx.assert_called_once()
        self.reg.OpenKey.side_effect = None
        self.setting.launcher.unlink()
        self.assertEqual(self.setting.state(False), 'off')
        self.assertEqual(self.setting.state(True), 'unavailable')

    def test_access_error_and_bad_input(self):
        self.reg.OpenKey.side_effect = PermissionError
        self.assertEqual(self.setting.state(), 'unavailable')
        self.assertEqual(self.setting.state(True), 'unavailable')
        for invalid in (0,1,{},'yes'):
            with self.assertRaises(ValueError):self.setting.state(invalid)

    @unittest.skipUnless(os.name=='nt','Windows only')
    def test_native_script_host_read_only(self):
        from guardian.login_start import _windows_script_host
        self.assertTrue(_windows_script_host().is_file())
