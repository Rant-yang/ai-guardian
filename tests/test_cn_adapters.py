import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from guardian.discovery import scan
from guardian.onboarding import Onboarding
from guardian.rules import assess


class DomesticAdapters(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        env = patch.dict('os.environ', {'DSH_HOME':str(self.home/'独立配置'), 'QWEN_HOME':''})
        env.start()
        self.addCleanup(env.stop)
        self.flow = Onboarding(self.home)

    def change(self, client, action):
        plan = self.flow.preview([client], action)
        result = self.flow.apply(plan['plan_id'], True)
        self.assertEqual(result['status'], 'completed')

    def test_cordis_patch_keeps_other_entries_and_detects_ownership_changes(self):
        client = 'deepseek-harness'
        path = self.flow.target(client)
        path.parent.mkdir()
        for original in (b'# test\r\n[]\r\n', b'# hello\n- id: keep\n  disabled: true\n'):
            path.write_bytes(original)
            self.change(client, 'install')
            self.change(client, 'install')
            self.assertEqual(path.read_text().count('ai-guardian-local-dsh'), 1)
            self.change(client, 'uninstall')
            self.assertEqual(path.read_bytes(), original)
        for unknown in ('key: other', '- id: ai-guardian-local-dsh', '---\n[]'):
            path.write_text(unknown)
            with self.assertRaisesRegex(ValueError, 'config_conflict'):
                self.flow.preview([client])
            self.assertEqual(path.read_text(), unknown)

    def test_qwen_custom_home_same_for_scan_preview_and_apply(self):
        root = self.home/'独立通义'
        with patch.dict('os.environ', {'QWEN_HOME':str(root)}):
            row = next(r for r in scan(self.home, {'QWEN_HOME':str(root)}, lambda cmd: None)['clients'] if r['id']=='qwen')
            self.assertEqual(row['configuration_source'], 'QWEN_HOME')
            target = root/'settings.json'
            self.assertEqual(row['configuration_scopes'][0]['configuration_path'], str(target))
            plan = self.flow.preview(['qwen'], 'install')
            self.assertEqual(plan['clients'][0]['path'], str(target))
            self.assertFalse(root.exists())
            self.assertEqual(self.flow.apply(plan['plan_id'], True)['status'], 'completed')
            self.assertTrue(target.is_file())
            self.change('qwen','uninstall')
            self.assertFalse((self.home/'.qwen').exists())

    def test_qwen_hooks_and_discovery_only_clients(self):
        self.change('qwen','install')
        path = self.flow.target('qwen')
        hooks = json.loads(path.read_text(encoding='utf8'))['hooks']
        self.assertEqual(set(hooks), {'PreToolUse','PostToolUse','PostToolUseFailure'})
        self.change('qwen','uninstall')
        self.assertEqual(json.loads(path.read_text()), {})
        rows = scan(self.home, {}, lambda command: None)['clients']
        self.assertEqual({row['id'] for row in rows if row['id'] in ('kimi','trae','codebuddy') and
                          not row['integration_available']}, {'kimi','trae','codebuddy'})
        self.assertTrue(assess('pwsh',{'command':'Get-Content .env.guardian.demo'}))
