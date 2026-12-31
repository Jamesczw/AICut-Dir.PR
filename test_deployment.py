"""Isolated Windows installer regression tests. No Adobe process or account needed."""
import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent/'bridge'))
import deploy_check as check,setup_director as setup

def host(version,runtime=12):
 return dict(path=rf'D:\Apps\Adobe {version}\Adobe Premiere Pro.exe',version=str(version),major=version,cep=str(runtime),runtime=runtime)
def state(*hosts):
 return dict(hosts=list(hosts),manual=True,issues=[],missing=[],skillOnly=False)
class TestDeployment(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.root=Path(tmp.name)
  env=patch.dict(os.environ,APPDATA=str(self.root/'roaming'),LOCALAPPDATA=str(self.root/'local'),CODEX_HOME=str(self.root/'codex'))
  env.start();self.addCleanup(env.stop)
  self.panel=self.root/'roaming/Adobe/CEP/extensions/local.aicut.director'
  self.skill=self.root/'codex/skills/aidir-cut-studiopr'
 def test_unknown(self):
  with patch.object(check,'display'),patch('builtins.input',return_value='s'):
   self.assertIsNone(check.choose(state(),True))
   with self.assertRaises(ValueError):check.choose(state(),False)
   with self.assertRaises(ValueError):check.choose(state(host(25,11)),False,True)
   with self.assertRaises(ValueError):check.choose(state(host(26)),False)
 def test_path_retry(self):
  with patch.object(check,'display'),patch('builtins.input',side_effect=['missing','custom']),patch.object(check,'inspect_machine',side_effect=[state(),state(host(25))]):
   self.assertEqual(check.choose(state(),True),host(25))
 def test_only(self):
  with patch.object(setup.gate,'require_install_login'),patch.object(setup,'ensure_desk',side_effect=AssertionError):
   setup.install(None)
   self.assertTrue((self.skill/'SKILL.md').is_file())
   self.assertFalse((self.root/'roaming').exists())
   self.assertEqual((self.root/'local/AIcutDirector/install-mode.txt').read_text(),'skill-only')
 def test_upgrade_preserves_mcp_path(self):
  legacy=self.skill.with_name('ai-cut-director')
  (legacy/'bridge').mkdir(parents=True)
  (legacy/'bridge/setup_director.py').touch()
  (legacy/'SKILL.md').write_text('---\nname: ai-cut-director\n---\n')
  with patch.object(setup.gate,'require_install_login'),patch.object(setup,'ensure_desk',return_value=self.root/'starter/work'):
   setup.install(host(25))
   self.assertIn('name: aidir-cut-studiopr',(legacy/'SKILL.md').read_text(encoding='utf8'))
   self.assertEqual(setup.host_agent.skill(),legacy)
   self.assertFalse(self.skill.exists())
   self.assertIn(str(legacy/'bridge/start_review.py'),(self.root/'local/AIcutDirector/runtime.txt').read_text(encoding='utf-16'))
   self.assertIn('<Menu>AiDir.Cut studioPR</Menu>',(self.panel/'CSXS/manifest.xml').read_text(encoding='utf8'))
 def test_compat(self):
  with patch.object(setup.gate,'require_install_login'),patch.object(setup,'ensure_desk',return_value=self.root/'starter/work'),patch.object(check,'display'):
   for v in (24,26,25):
    setup.install(check.choose(state(host(v)),False,True))
    data=(self.panel/'CSXS/manifest.xml').read_text()
    self.assertIn(f'[{v}.0,{v+1}.0)',data)
    self.assertIn('[25.0,26.0)',(self.skill/'bridge/cep/CSXS/manifest.xml').read_text())
    self.assertEqual((self.root/'roaming/AIcutDirector/premiere.txt').read_text(),host(v)['path'])
   setup.install(None)
   self.assertEqual((self.panel/'CSXS/manifest.xml').read_text(),data)
 def test_order(self):
  rows=[host(26),host(25,11),host(25),host(23)]
  self.assertEqual(sorted(rows,key=check.rank)[0],host(25))
  with self.assertRaises(ValueError):check.manifest(b'',host(23))
if __name__=='__main__':unittest.main()

