"""Offline checks for the packaged workbench. No account, source footage or Premiere needed."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'bridge'))
import animation_audio
import commercial
import setup_director
import voice_desk


class Workbench(unittest.TestCase):
    def test_package_has_panel_and_motion_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'bundle.zip'
            setup_director.package(target)
            with ZipFile(target) as package:
                files = set(package.namelist())
                for name in ['commercial.py', 'commercial.jsx', 'art.py', 'animation_audio.py',
                             'studio.js', 'studio.html', 'cep/index.html', 'cep/CSXS/manifest.xml']:
                    self.assertIn('aidir-cut-studiopr/bridge/' + name, files)
                self.assertFalse({'auth.json', 'codex-path.txt', 'conversation.json', 'thread.txt'}
                                 & {Path(p).name for p in files})
                js = package.read('aidir-cut-studiopr/bridge/studio.js').decode('utf8')
                self.assertIn('acTabs', js)
                self.assertIn('acFocusMap', js)

    def test_guide_is_optional_and_offline(self):
        with patch('astra.decide', side_effect=AssertionError('unexpected Agent request')):
            self.assertIn('操作实证短片', commercial.recipe('操作实证短片'))
            self.assertEqual(commercial.recipe('普通场景'), '')

    def test_pasted_table_keeps_text_and_skips_blank_rows(self):
        data = '主文案\t副标题\n001\t增长 12%\n\n002\t继续'
        self.assertEqual(commercial.sheet({'table': data}),
                         [(2, {'主文案': '001', '副标题': '增长 12%'}),
                          (4, {'主文案': '002', '副标题': '继续'})])
        with self.assertRaises(ValueError):
            commercial.sheet({'table': '主文案\t主文案\na\tb'})

    def test_focus_bounds_and_title_cap(self):
        with patch('visual_memory.summary', return_value={}), \
             patch('astra.decide', side_effect=AssertionError('unexpected Agent request')):
            x = dict(cine='局部聚焦演示', text='页面', focus=[5, 95])
            p = {'时长秒': 3}
            commercial.configure(None, x, p)
            self.assertEqual((p['锚点X'], p['锚点Y']), (5, 95))
            with self.assertRaises(ValueError):
                commercial.configure(None, dict(x, focus=[0, 50]), {'时长秒': 3})
            with self.assertRaises(ValueError):
                commercial.configure(None, dict(cine='逐词重音', text='开始｜结束'), {'时长秒': 6})

    def test_local_pulse_rejects_stale_selection(self):
        with patch('sound.get', return_value=(None, dict(rev=2, items=[]))), \
             patch('sound.ff', side_effect=AssertionError('must not decode stale media')):
            with self.assertRaisesRegex(ValueError, '重新读取'):
                commercial.pulse_asset(None, dict(pulse=dict(rev=1, index=0, start=0)), 3)

    def test_animation_cues_respect_direction_and_loop(self):
        self.assertEqual(animation_audio.events('UI 操作演示', {}, 101), [(45, '点击')])
        self.assertEqual(animation_audio.events('UI 操作演示', {'反向': True}, 101), [(55, '点击')])
        self.assertEqual(animation_audio.events('UI 操作演示', {'循环': True}, 101), [])

    def test_free_voice_uses_only_selected_role(self):
        roles = {'A': {'direction': '沉稳', 'speed': .9}, 'B': {'direction': '兴奋'}}
        with patch('voice_desk.shared', return_value={}), \
             patch('voiceclone.produce', return_value=['mock.wav']) as produce:
            voice_desk.free_job(None, {}, {'voiceSettings': roles}, 'A', '只读这句')
            job = produce.call_args.args[1]
            self.assertEqual([row['line'] for row in job['shots']], ['只读这句'])
            self.assertEqual(job['settings']['speed'], .9)
            self.assertLess(job['shots'][0]['stylePitch'], 0)
            voice_desk.free_job(None, {}, {'voiceSettings': {}}, 'A', '恢复默认')
            self.assertNotIn('stylePitch', produce.call_args.args[1]['shots'][0])


if __name__ == '__main__':
    unittest.main()
