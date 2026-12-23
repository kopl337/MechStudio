import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import context_manager as ctx
import engine
from test_engine import example


class Context(unittest.TestCase):
    def state(self):
        p=example()
        return dict(current='report',p=p,history=[dict(step='report',version=str(i),name='传动计算',message=f'复核第{i}项',answer='传动比计算结果。'+'计算说明'*400+'。需查样本。') for i in range(200)],memory=dict(locks=['module'],items=[dict(kind='核心要求',text='禁止改用链轮',locked=True,step=''),dict(kind='参数',text='其他步骤的备注',step='film')]))

    def test_long(self):
        state=self.state();before=copy.deepcopy(state)
        text,r=ctx.plan(state,{},'步骤','要求','校核','技能','资料')
        print('200 records',r['original'],r['used'],r['cap'])
        self.assertEqual(state,before);self.assertTrue(r['compressed']);self.assertFalse(r['blocked']);self.assertLess(r['used'],r['cap'])
        self.assertIn('禁止改用链轮',text);self.assertNotIn('其他步骤的备注',text);self.assertIn('199',r['versions'])
        self.assertTrue(ctx.plan(state,{'auto':False},'','','','','')[1]['blocked'])
        state['stale']=['report'];self.assertEqual(ctx.plan(state,{},'','','','','')[1]['versions'],[])

    def test_no_request_on_overflow(self):
        st=self.state();st['memory']['items'][0]['text']='不可删'*8000
        with tempfile.TemporaryDirectory() as d,patch.object(engine,'chat') as mock:
            with self.assertRaisesRegex(ValueError,'未发送'):
                engine.run(st['p'],dict(id='report',name='校核',prompt=''),Path(d)/'result',[],'',{'model':'test'},'','',state=st)
            mock.assert_not_called()

    def test_guard(self):
        st=self.state();st['current']='design';p=st['p'].copy()
        with tempfile.TemporaryDirectory() as d,patch.object(engine,'chat',return_value=json.dumps(dict(reply='修改',patch=dict(module=4)))):
            out=Path(d)/'result'
            with self.assertRaisesRegex(ValueError,'锁定'):
                engine.run(p,dict(id='design',name='方案',prompt=''),out,[],'',{'model':'test'},'','',state=st)
            self.assertFalse(out.exists())
