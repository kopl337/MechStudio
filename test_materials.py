import base64
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from PIL import Image
import engine
import materials


def scan():
    buf=io.BytesIO()
    Image.new('RGB',(80,100),'red').save(buf,'PDF',save_all=True,append_images=[Image.new('RGB',(80,100),'blue')])
    return buf.getvalue()


class ScanTest(unittest.TestCase):
    def test_page_range(self):
        self.assertEqual(materials.page_numbers('1,3-4,3',5),[1,3,4])
        for bad in ['0','2-1','3,20','1-17','-1','']:
            with self.assertRaises(ValueError):materials.page_numbers(bad,17)

    def test_request(self):
        seen=[]
        class Local(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers['Content-Length'])))['messages'][1]['content'])
                self.send_response(200);self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"ok"}}]}')
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d,HTTPServer(('127.0.0.1',0),Local) as server:
            path=Path(d);raw=scan();f=materials.store(path,'扫描.pdf',raw)
            cfg=dict(model='test',url=f'http://127.0.0.1:{server.server_port}/v1',key='testing')
            f['byStep']={'report':{'mode':'images','span':'2'},'slides':{'mode':'file'},'skip':{'mode':'off'}}
            for stage in ('report','slides'):
                files,parts,_=materials.prepare(path,dict(current=stage,files=[f]),True)
                self.assertFalse(files)
                threading.Thread(target=server.handle_request,daemon=True).start()
                self.assertEqual(engine.chat(cfg,'校核',parts),'ok')
            img=base64.b64decode(seen[0][-1]['image_url']['url'].split(',')[1]);self.assertGreater(Image.open(io.BytesIO(img)).getpixel((50,50))[2],240)
            self.assertIn('第 2 页',seen[0][1]['text']);self.assertEqual(len(seen[0]),3)
            self.assertEqual(base64.b64decode(seen[1][-1]['file']['file_data'].split(',')[1]),raw)
            self.assertEqual(materials.prepare(path,dict(current='skip',files=[f]),True),([],[],[]))
