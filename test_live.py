"""End-to-end local mock: partial reply must be visible before the server finishes."""
import json
import os
import sys
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.request import Request,urlopen


class Provider(BaseHTTPRequestHandler):
    def do_POST(self):
        request=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.calls.append(request)
        if request['model']=='error':return self.send_error(429)
        self.send_response(200)
        if not request.get('stream'):
            self.send_header('Content-Type','application/json');self.end_headers()
            return self.wfile.write(json.dumps({'choices':[{'message':{'content':'完整非流式结果'}}]}).encode())
        self.send_header('Content-Type','text/event-stream');self.end_headers()
        def emit(delta):
            self.wfile.write(('data: '+json.dumps({'choices':[{'delta':delta}]})+'\n\n').encode());self.wfile.flush()
        emit({'reasoning_content':'NOT_FOR_DISPLAY'})
        emit({'content':'建议先核对工件尺寸与最大切削力，再确定夹紧机构。\n\n方案 A：采用偏心压紧机构，适用于重复装夹。\n方案 B：采用螺旋压板，便于调节压紧行程。\n\n待确认：工件材料、定位基准、夹紧点间距与允许变形。\n'})
        self.server.release.wait(15)
        emit({'content':'核对夹紧力上限并预留装拆空间。'})
        self.wfile.write(b'data: [DONE]\n\n')


def check(url):
    from playwright.sync_api import sync_playwright
    with ThreadingHTTPServer(('127.0.0.1',0),Provider) as server,sync_playwright() as playwright:
        server.release=threading.Event();server.calls=[]
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=playwright.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1440,'height':900});page.set_default_timeout(7000)
        page.on('dialog',lambda d:d.accept());page.on('pageerror',lambda e:print('JS error:',e))
        page.goto(url,wait_until='networkidle');page.fill('#subject','铣削夹具设计');page.click('#begin')
        page.click('#models');page.check('#on')
        form=page.locator('[data-key="all"] input')
        for i,v in enumerate(['本地模拟模型','mock-key-0001',f'http://127.0.0.1:{server.server_port}/v1']):form.nth(i).fill(v)
        page.click('#content .primary');page.fill('#msg','比较两种夹紧方式，标注需要补充的设计参数。')
        page.evaluate('''()=>{let c=document.createElement('canvas');c.width=300;c.height=150;let g=c.getContext('2d');g.fillStyle='#edf4f2';g.fillRect(0,0,300,150);g.strokeStyle='#264e49';g.lineWidth=6;g.strokeRect(28,90,241,32);g.strokeRect(130,52,80,38);g.beginPath();g.moveTo(70,90);g.lineTo(70,28);g.lineTo(177,28);g.lineTo(177,52);g.stroke();c.toBlob(b=>{let dt=new DataTransfer();dt.items.add(new File([b],'夹持草图.png',{type:'image/png'}));document.querySelector('#msg').dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt}))})}''')
        page.locator('#imageList img').wait_for();page.click('#run');page.locator('#allowAccess').wait_for();assert not server.calls
        page.screenshot(path='consent-test.png');page.click('#denyAccess');assert not server.calls
        page.click('#run');page.click('#allowAccess')
        page.locator('#liveReply').filter(has_text='最大切削力').wait_for()
        assert 'NOT_FOR_DISPLAY' not in page.inner_text('#livePage')
        assert page.is_hidden('#liveFinal') and page.is_visible('main')
        assert server.calls[0]['messages'][1]['content'][-1]['image_url']['url'].startswith('data:image/jpeg;base64,')
        page.wait_for_timeout(450);page.screenshot(path='live-test.png');page.locator('nav button').nth(1).click();assert page.locator('#imageList img').count()==0;page.click('#liveTab')
        assert page.is_visible('#liveReply')
        server.release.set();page.locator('#liveState').filter(has_text='执行完成').wait_for()
        assert '装拆' in page.inner_text('#liveReply') and '步骤记录.md' in page.text_content('#liveLog')
        page.click('#history');page.locator('#content summary').first.click();page.get_by_text('查看执行记录',exact=True).click()
        page.click('#models');form.nth(3).uncheck();page.click('#content .primary');page.click('#run')
        page.locator('#liveReply').filter(has_text='完整非流式结果').wait_for();assert len(server.calls)==2
        page.click('#models');form.first.fill('error');page.click('#content .primary');page.click('#run')
        page.locator('#liveFinal').filter(has_text='429').wait_for();assert page.is_enabled('#title')
        assert 'mock-key' not in page.inner_text('#livePage')
        page.click('#models');form.nth(2).fill(f'http://localhost:{server.server_port}/v1');page.click('#content .primary');page.click('#run');page.click('#denyAccess');assert len(server.calls)==3
        page.click('#models');form.nth(2).fill(f'http://127.0.0.1:{server.server_port}/v1');page.click('#content .primary')
        page.evaluate('''async()=>{const dt=new DataTransfer();let c=document.createElement('canvas');const blob=await new Promise(r=>c.toBlob(r));dt.items.add(new File([blob],'paste.png',{type:'image/png'}));document.querySelector('#msg').dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}))}''')
        page.locator('#imageList img').nth(1).wait_for();page.click('#run');page.click('#denyAccess');assert len(server.calls)==3
        page.click('#permission');page.get_by_text('撤销全部授权').click();page.click('#run');page.click('#denyAccess');assert len(server.calls)==3
        page.fill('#msg','独立步骤草稿');page.locator('nav button').nth(1).click();assert page.input_value('#msg')==''
        page.locator('nav button').first.click();assert page.input_value('#msg')=='独立步骤草稿'
        page.click('#projects');page.locator('#content .item button').first.click();page.locator('#imageList img').nth(1).wait_for()
        assert page.input_value('#msg')=='独立步骤草稿';page.click('#run');page.click('#denyAccess');assert len(server.calls)==3
        print('Live partial + switch + history + nonstream + failure OK')
        browser.close();server.shutdown()


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        command=sys.argv[1:] or [sys.executable,str(Path(__file__).with_name('app.py'))]
        proc=subprocess.Popen(command+['--test'],env={**os.environ,'MECH_HOME':temp})
        flag=Path(temp)/'test.url.txt'
        try:
            for _ in range(200):
                if flag.exists() and flag.stat().st_size:break
                time.sleep(.1)
            url=flag.read_text('utf8');check(url)
        finally:
            if flag.exists():urlopen(Request(url+'exit',b'{}',{'Origin':url.rsplit('/',2)[0],'X-Studio':'1'}),timeout=5).close()
            proc.wait(10)
