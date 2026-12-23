import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import app
import destinations


class Output(unittest.TestCase):
    def test_switch(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp,patch.object(app,'DATA',Path(tmp),create=True),patch.object(app,'skills',return_value={}):
            root=app.project('a'*16)
            base=root.parent/'测试目录';base.mkdir()
            state=dict(p=dict(title='夹具',kind='custom',level=1,idea=''),files=[],current='design',history=[],steps=[dict(id='design',prompt='',name='总体方案',enabled=True,skills=[])])
            args=dict(id=root.name,state=state,message='')
            self.assertIsNone(destinations.register(root,None,''))
            with patch.object(destinations,'pick_folder',return_value=base):
                selected=app.action('pickOutput',dict(id=root.name))
                loc=app.action('confirmOutput',dict(id=root.name,title='中文/测试',path=selected))
            state['outputKey']=loc['key']
            app.action('run',args)
            first=state['history'][0]['version']
            self.assertEqual(app.action('load',args)['outputPath'],loc['path'])
            del state['outputKey']
            app.action('run',args)
            self.assertTrue((Path(loc['path'])/first/'参数.json').exists())
            self.assertEqual(destinations.version_path(root,first),Path(loc['path'])/first)
            self.assertTrue((root/'outputs'/state['history'][1]['version']/'参数.json').exists())
            with self.assertRaises(ValueError):destinations.version_path(root,'../')
            with self.assertRaises(ValueError):destinations.directory(root,'unknown')
