"""Offline camera direction, preset and packaging regression checks."""
from pathlib import Path
import sys, unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent / 'bridge'))
import editable, setup_director, shot_design

class Cinema(unittest.TestCase):
    def test_board(self):
        self.assertIn('消失点', shot_design.board({'desc':'穿越入口'})['运镜建议'])
        self.assertEqual('固定', shot_design.board({'desc':'进入','camera':'固定'})['运镜建议'])

    def test_presets_need_no_network(self):
        self.assertIn('bridge/cinema.jsx', setup_director.FILES)
        self.assertEqual(len(set(editable.CINE)), 10)
        with patch('visual_memory.summary', return_value={}), patch('astra.decide', side_effect=AssertionError('unexpected Agent')):
            for kind in editable.CINE:
                for opaque in (True, False):
                    p={'时长秒':2}
                    editable.cinema_params(None,dict(cine=kind,opaque=opaque),p)
                    self.assertEqual(p['镜头'],kind)
                    self.assertEqual(p['透明通道'],not opaque)
