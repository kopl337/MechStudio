import os,sys,time,tempfile,subprocess
from pathlib import Path
from urllib.request import Request,urlopen
from playwright.sync_api import sync_playwright
from test_books import sample


def run(url):
    with sync_playwright() as pl:
        b=pl.chromium.launch(channel='msedge',headless=True)
        page=b.new_page(viewport={'width':1500,'height':1000});page.set_default_timeout(8500)
        page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url,wait_until='networkidle');page.fill('#subject','两级传动试验台');page.select_option('#mode','gear')
        page.fill('#intent','按教材核对传动比与齿轮尺寸，优先使用标准模数。')
        with page.expect_file_chooser() as picker:page.click('#resources')
        picker.value.set_files(dict(name='传动教材.pdf',mimeType='application/pdf',buffer=sample()))
        page.locator('#initialFiles .file').wait_for();page.click('#begin');page.click('#bookOpen');page.click('#bk-index')
        page.locator('#bk-status').filter(has_text='文字层').wait_for();page.fill('#bk-q','齿轮设计');page.click('#bk-find');page.locator('#bk-top').wait_for();page.click('#bk-top');page.click('#bk-apply');page.locator('#dialog').wait_for(state='hidden')
        assert page.evaluate('s.files[0].byStep.design.span')=='2'
        page.click('#memOpen');page.get_by_text('＋ 新增记忆').click();page.fill('#memText','禁止使用链传动，输入电机安装位置不可变。');page.get_by_text('保存记忆').click();page.get_by_text('锁定',exact=True).first.click();page.get_by_text('工程参数',exact=True).click();page.locator('#mem tbody tr').filter(has_text='模数').locator('button').click();page.click('#close')
        page.click('#params');assert page.is_disabled('#p_module');page.fill('#p_z2','72');page.get_by_text('应用并复算').click();page.locator('#staleList').wait_for()
        page.evaluate('''()=>{s.history=Array.from({length:100},(_,i)=>({step:'design',version:'V'+i,name:'总体方案',message:'对照第'+i+'轮齿轮尺寸',answer:'需复核接触强度。'+'试验台轴承选型与载荷。'.repeat(80),outputs:[],model:'本机模拟'}));s.stale=s.stale.filter(k=>k!=='design');render()}''')
        page.locator('#ctxMeter').filter(has_text='已整理').wait_for();page.wait_for_timeout(500);page.screenshot(path='v07-test.png');page.click('#ctxDetails');page.locator('.contextDetail').wait_for();page.screenshot(path='v07-detail.png');page.click('#close');page.click('#memOpen');page.get_by_text('版本回退',exact=True).click();page.locator('#memBody summary').first.click();page.get_by_text('恢复此项',exact=True).first.click();page.wait_for_timeout(400);assert page.evaluate('s.p.z2')==80
        assert not errors,errors;print('PDF selection, memory lock, 100-history compression and restore OK');b.close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        p=subprocess.Popen([sys.argv[1],'--test'],env={**os.environ,'MECH_HOME':temp});flag=Path(temp)/'test.url.txt'
        try:
            for _ in range(150):
                if flag.exists() and flag.stat().st_size:break
                time.sleep(.1)
            url=flag.read_text('utf8');run(url)
        finally:
            if flag.exists():urlopen(Request(url+'exit',b'{}',{'Origin':url.rsplit('/',2)[0],'X-Studio':'1'}),timeout=5).close()
            p.wait(10)
