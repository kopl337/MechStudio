import tempfile
import json
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from xml.etree.ElementTree import fromstring

import engine
import engineering


def example():
    return dict(title='齿轮减速试验',idea='稳速',kind='gear',level=3,rpm=1440,z1=20,z2=80,module=2,width=25,bore=16,ratio=12,stops=12,stroke=62,power=1.5,torque=70,target=120,eff=.9,service=1.3,rated=150,drawings=engine.SHEETS,improvements=[])


class TestEngine(unittest.TestCase):
    def test_limits(self):
        self.assertIn('107.4375',engineering.calculate(example()))
        for k,v in [('ratio',0),('eff',1.1),('z1',20.3),('bore',39)]:
            with self.assertRaises(ValueError):
                engine.validate({**example(),k:v})

    def test_sources(self):
        with tempfile.TemporaryDirectory() as d:
            for func in (engineering.report,engineering.slides):
                out=func(example(),Path(d),'','')
                text=engine.extract(out.name,out.read_bytes())
                self.assertIn('齿轮',engine.context([dict(chunks=text,task=True)],'齿轮'))

    def test_model(self):
        calls=[]
        class Mock(BaseHTTPRequestHandler):
            def do_POST(self):
                calls.append((self.path,json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
                self.send_response(200);self.end_headers()
                self.wfile.write(json.dumps({'choices':[{'message':{'content':json.dumps({'reply':'修改完成','patch':{'stops':9,'kind':'feeder'}})}}]}).encode())
        with HTTPServer(('127.0.0.1',0),Mock) as srv, tempfile.TemporaryDirectory() as d:
            threading.Thread(target=srv.handle_request,daemon=True).start()
            cfg=dict(url=f'http://127.0.0.1:{srv.server_port}/v1',model='model-test',key='test-only-123')
            p=example(); folder=Path(d)/'run'
            engine.run(p,dict(id='design',name='设计',skills=[],prompt=''),folder,[],'示例技能',cfg,'九工位','')
            self.assertEqual(p['stops'],9)
            self.assertEqual(calls[0][0],'/v1/chat/completions')
            self.assertEqual(calls[0][1]['model'],'model-test')
            self.assertIn('示例技能',calls[0][1]['messages'][1]['content'])
            self.assertTrue(all(cfg['key'] not in f.read_text('utf8') for f in folder.iterdir()))

    def test_export(self):
        import cad
        with tempfile.TemporaryDirectory() as d:
            p=example(); folder=Path(d)
            cad.plan(p,folder,'');cad.drawing(p,folder,'')
            self.assertEqual(len(list(folder.glob('*.dxf'))),4)
            for f in folder.glob('*.py'):
                compile(f.read_text('utf8'),f.name,'exec')
            for kind in engine.KINDS:
                p.update(title='abc</script>&',kind=kind)
                fromstring(engine.diagram(p))
                self.assertNotIn('abc</script>',engine.scene(p))


if __name__=='__main__':
    unittest.main()
