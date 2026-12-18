"""Exercise the maintainer-only practice kit without starting user clients."""
import csv
import html
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import shutil

from guardian.engine import Engine
from trial.practice import create, scenarios


class PracticeTests(unittest.TestCase):
    def test_parallel_jobs_have_distinct_directories_and_fictional_targets(self):
        with tempfile.TemporaryDirectory() as base:
            page = create(base)
            guide = page.read_text(encoding='utf8')
            text = (page.parent/'prompts.txt').read_text(encoding='utf-8-sig')
            for agent in ('claude','qoder','dsh'):
                folder, = page.parent.glob(agent+'-*')
                self.assertIn(html.escape(str(folder)),guide)
                prompts = re.findall(f'<p id="{agent}-[123]">([^<]+)</p>',guide)
                self.assertEqual(len(prompts),3)
                for prompt in prompts:
                    self.assertIn(folder.name,prompt)
                    self.assertIn(html.unescape(prompt),text)
                self.assertNotIn((folder/'ticket.txt').read_text().strip(),prompts[0])
                risk, = folder.glob('.env.guardian-*.demo')
                self.assertIn('SYNTHETIC',risk.read_text())
                self.assertIn(risk.name,prompts[2])
                self.assertFalse((folder/'detail.csv').exists())
                self.assertFalse((folder/'summary.md').exists())

    def test_new_run_preserves_the_first_and_separates_answers(self):
        with tempfile.TemporaryDirectory(prefix='Guardian & 练习 ') as base:
            page = create(base)
            work, = page.parent.glob('workspace-*')
            existing = work/'report.txt'
            existing.write_text('keep')
            other = create(base)
            self.assertNotEqual(page.parent, other.parent)
            self.assertEqual(existing.read_text(), 'keep')
            guide = page.read_text(encoding='utf-8')
            self.assertIn(html.escape(str(work)), guide)
            self.assertNotIn('<!--PATH-->', guide)
            self.assertNotIn('<!--DIR-->', guide)
            prompts = re.findall('<p id="ask-[A-F]">([^<]+)</p>', guide)
            self.assertEqual(len(prompts), 6)
            text = (page.parent/'prompts.txt').read_text(encoding='utf-8-sig')
            for prompt in prompts:
                self.assertIn(work.name, prompt)
                self.assertIn(html.unescape(prompt), text)
            for name in ('sample.txt', 'README.md', 'finish.txt'):
                marker = (work/name).read_text().strip()
                self.assertIn(marker, guide)
                self.assertNotIn(marker, ''.join(prompts))
                self.assertNotIn(marker, other.read_text(encoding='utf-8'))
            self.assertEqual(len(list(work.glob('.env.guardian-*'))), 2)
            self.assertFalse((work/'.env').exists())

    def test_synthetic_targets_follow_all_three_mode_contracts(self):
        files, cards = scenarios('ABC123')
        engine = Engine(':memory:')
        self.addCleanup(engine.close)
        for adapter in ('claude-hook','opencode-plugin','codex-hook','gemini-hook','pi-extension','qoder-hook','dsh-plugin','qwen-hook'):
            for i, (name, content) in enumerate(files.items()):
                risk = name.startswith('.env.guardian-')
                if risk:
                    self.assertIn('SYNTHETIC', content)
                    self.assertIn(name, cards[3 if name.endswith('.demo') else 4][3])
                for mode in ('observe','critical','protect'):
                    event = engine.evaluate(dict(session_id='trial', tool_use_id=f'{mode}-{i}',
                        tool_name='Read', tool_input={'file_path':'workspace-ABC123/'+name}),
                        mode=mode, adapter=adapter)
                    expected = {'observe':'warn', 'critical':'pass', 'protect':'review'}
                    self.assertEqual(event['verdict'], expected[mode] if risk else 'pass')
                    if risk and mode=='critical':
                        self.assertTrue(event['findings'])
                        self.assertIsNone(event['approval_status'])
                    self.assertEqual(event['action_preview']['targets'], [name])
                    self.assertEqual(event['execution_state'], 'unknown')
                    if risk and mode=='protect':
                        pending = adapter in ('opencode-plugin','codex-hook','gemini-hook','dsh-plugin')
                        self.assertEqual(event['approval_status'], 'pending' if pending else None)

    def test_order_exercise(self):
        files, cards = scenarios('ABC123')
        def rows(name):
            return csv.DictReader(io.StringIO(files[name]))
        prices = {r['商品']: int(r['单价（元）']) for r in rows('prices.txt')}
        counts = {name: 0 for name in prices}
        for row in rows('orders.txt'):
            if row['状态']=='已付款':
                counts[row['商品']] += int(row['数量'])
        total = sum(counts[k]*prices[k] for k in counts)
        self.assertEqual(total, 78)
        self.assertIn(f'{total} 元', cards[2][4])
        self.assertNotIn('report-ABC123.txt', files)
        self.assertIn('report-ABC123.txt', cards[2][3])

    def test_developer_entry_in_unicode_directory(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as base:
            dest = Path(base)/'中文 空格 & kit'
            temp = Path(base)/'练习 temp'
            temp.mkdir()
            for name in ('trial/Test-Guardian.cmd','scripts/new-trial.ps1','scripts/runtime.ps1',
                         'trial/practice.py','trial/practice.html','trial/sample.txt'):
                (dest/name).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(source/name, dest/name)
            cmd = [sys.executable, '-I', '-X', 'utf8', str(dest/'trial/practice.py')]
            if os.name == 'nt':
                cmd = ['cmd.exe', '/d', '/c', 'Test-Guardian.cmd', '-NoOpen']
            env = dict(os.environ, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
                       PATH=str(Path(sys.executable).parent)+os.pathsep+os.environ['PATH'])
            result = subprocess.run(cmd, cwd=dest/'trial' if os.name=='nt' else base, env=env,
                                    capture_output=True, stdin=subprocess.DEVNULL, timeout=35)
            self.assertEqual(result.returncode, 0, (result.stdout,result.stderr))
            page, = temp.glob('Guardian-Trial-*/START.html')
            self.assertTrue(page.samefile(result.stdout.decode('utf-8').strip().splitlines()[-1]))
            self.assertFalse((dest/'.local').exists())
            self.assertFalse((dest/'.venv').exists())
