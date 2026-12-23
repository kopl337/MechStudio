from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import budget
import engine


class Budget(unittest.TestCase):
    def test_costs(self):
        self.assertEqual(budget.snapshot(None,{}),'')
        book={'total':200000,'rows':[dict(state='paid',step='design',amount=36025),dict(state='held',step='cad',amount=50000,note='私人备注')]}
        step=dict(id='cad',name='参数化建模',prompt='',skills=[])
        summary=budget.snapshot(book,step)
        self.assertIn('本步骤已预留 500.00',summary)
        self.assertIn('剩余可用 1139.75',summary)
        self.assertIn('本步骤已预留 0.00',budget.snapshot(book,{'id':'film'}))
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp,patch.object(engine,'chat',return_value='预算建议') as chat:
            p=dict(title='项目',idea='',kind='custom',level=2)
            engine.run(p,step,Path(tmp)/'new',[],'',{'model':'mock'},'','',summary)
            prompt=chat.call_args.args[1]
            self.assertIn(summary,prompt)
            self.assertNotIn('私人备注',prompt)
        book['total']=0
        self.assertIn('超预算 860.25',budget.snapshot(book,step))
        book['total']=-1
        with self.assertRaises(ValueError):budget.snapshot(book,step)
