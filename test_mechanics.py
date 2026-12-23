import tempfile
import unittest
from pathlib import Path

import engine
import mechanics
from test_engine import example


class MechanicsTest(unittest.TestCase):
    def test_gear_analysis(self):
        p = example()
        text = mechanics.calculate(p)
        self.assertIn('切向力', text)
        self.assertIn('不是 Adams/Abaqus/CalculiX', text)
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            note = mechanics.report(p, folder, '', False)
            for name in ('运动采样.csv', '受力初算.csv', '运动与受力分析.md', 'CAE仿真任务卡.md'):
                self.assertTrue((folder / name).is_file(), name)
            self.assertIn('Adams', (folder / 'CAE仿真任务卡.md').read_text('utf8'))
            self.assertIn('CalculiX', (folder / 'CAE仿真任务卡.md').read_text('utf8'))
            self.assertIn('运动采样', note)

    def test_slider_samples(self):
        p = dict(example(), kind='slider', stroke=80)
        result = mechanics.study(p)[1]
        self.assertEqual(len(result['samples']), 181)
        self.assertGreater(result['max_velocity_m_s'], 0)
        self.assertGreater(result['max_acceleration_m_s2'], 0)
        self.assertGreater(result['max_slider_force_n'], 0)
        self.assertIn('死点', mechanics.preview(p))

    def test_custom_card(self):
        p = dict(example(), kind='custom', title='自由夹具')
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            mechanics.report(p, folder, '', True)
            self.assertIn('自由课题', (folder / 'CAE仿真任务卡.md').read_text('utf8'))
            self.assertIn('自由课题', mechanics.preview(p))

    def test_offline_step_and_migration(self):
        p = example()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / 'out'
            # 离线运行走 engine.run 的本地分析分支，不调用任何 API
            answer = engine.run(p, dict(id='analysis', name='运动与受力分析', prompt='', skills=[]),
                                out, [], '', None, '', '', state=dict(p=p, current='analysis', history=[]))
            self.assertIn('CAE', answer)
            self.assertTrue((out / 'CAE仿真任务卡.md').is_file())
        state = engine.normalize({'steps': [{'id': 'route', 'name': '机构运动简图'}, {'id': 'film', 'name': '进化演示'}]})
        self.assertEqual([s['id'] for s in state['steps']], ['route', 'analysis', 'film'])
        self.assertEqual(state['steps'][-1]['name'], '视频演示')


if __name__ == '__main__':
    unittest.main()
