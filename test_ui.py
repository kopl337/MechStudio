"""Optional desktop UI smoke test. Uses a temporary profile, no external services."""
import os
import sys
import subprocess
import time
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright


def check(url):
    with sync_playwright() as pl:
        browser=pl.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1440,'height':900})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda e:print(e.text[:160]) if e.type=='error' else None)
        page.goto(url,wait_until='networkidle')
        page.set_default_timeout(9000)
        page.locator('#subject').wait_for()
        page.screenshot(path='home-test.png',full_page=True)
        assert page.locator('#subject').input_value()=='' and not page.locator('iframe').count()
        if os.getenv('TEST_SCAN'):
            page.once('dialog',lambda dialog:dialog.accept(os.environ['SCAN_PASS']))
            with page.expect_file_chooser() as picker:page.locator('#resources').click()
            picker.value.set_files(os.environ['TEST_SCAN'])
            page.locator('#initialFiles .readChoice').click()
            page.locator('#peekN').fill('10');page.locator('#peek').click()
            page.locator('#peekImg').wait_for();page.locator('#peekImg').evaluate('img=>img.decode()')
            assert page.locator('#peekImg').evaluate('img=>img.naturalHeight')>500
            page.locator('#pageSpan').fill('10,21-22');page.locator('#applyRead').click()
            assert '10,21-22' in page.locator('#initialFiles').inner_text()
            print('PDF preview OK',page.evaluate('s.files[0].pages'))
            page.locator('#initialFiles .file button').first.click()
        assert set(page.evaluate('meta.builtins')) >= {'autocad-automation','machine-skill','solidworks-automation','solidworks-engineering-drawing','solidworks-vibecad','docx','pptx','adams-evidence-mbd','abaqus','calculix-fem','abaqus-static-analysis'}
        page.locator('#library').click();page.locator('#content .item').first.wait_for()
        page.screenshot(path='skills-test.png');page.locator('#close').click()
        page.locator('[data-type=thesis]').click()
        page.locator('[data-tier="5"]').click()
        assert '开题' in page.locator('#overview').inner_text()
        page.locator('#subject').fill('实验室夹具设计')
        output=Path(page.evaluate('meta.projectsPath'))/'中文成果路径';output.mkdir(exist_ok=True)
        page.locator('#startOutput .chooseOutput').click();page.locator('#folderPath').fill(str(output))
        page.get_by_text('确认输出位置',exact=True).click();page.locator('#dialog').wait_for(state='hidden')
        assert '中文成果路径' in page.locator('#startOutput').inner_text()
        page.locator('#constraints').fill('预算不超过 1.2 万元')
        assert page.locator('#totalCost').input_value()=='12000'
        page.locator('#constraints').fill('总预算 2000 元，优先采用标准件')
        assert page.locator('#totalCost').input_value()=='2000'
        from docx import Document
        from io import BytesIO
        template=Document();template.add_paragraph('学校封面 {{课题名称}}');template.add_paragraph('{{正文}}');template.add_paragraph('附页')
        buf=BytesIO();template.save(buf)
        page.locator('#startTemplate input').set_input_files(dict(name='学校模板.docx',mimeType='application/vnd.openxmlformats-officedocument.wordprocessingml.document',buffer=buf.getvalue()))
        page.locator('#startTemplate .file').wait_for()
        page.locator('#editPlan').click();page.locator('#fe-add').click()
        page.locator('#fe-name').fill('夹持力验证');page.locator('#fe-prompt').fill('分析夹具的防滑边界')
        page.locator('#fe-criteria').fill('检查接触压力和工件变形');page.locator('#fe-format').select_option('docx')
        page.screenshot(path='editor-test.png')
        page.locator('#fe-save-as').click();page.locator('#fe-title').fill('夹具设计流程')
        page.locator('#fe-save-template').click();page.locator('#fe-naming').wait_for(state='hidden')
        page.locator('#fe-apply').click()
        with page.expect_file_chooser() as picker:page.locator('#briefUpload').click()
        picker.value.set_files([dict(name=f'约束{i}.txt',mimeType='text/plain',buffer='材料：铝合金'.encode()) for i in (1,2)])
        page.locator('#startBatch').filter(has_text='2 / 2 份').wait_for()
        page.locator('#resources').evaluate('''el=>{const dt=new DataTransfer();for(const n of ['工艺.txt','标准.md','坏文件.xyz'])dt.items.add(new File(['试验'],n));el.dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}))}''')
        page.locator('#startBatch').filter(has_text='2 / 3 份').wait_for()
        assert page.evaluate('s.files.map(f=>f.task)')==[True,True,False,False]
        assert '坏文件.xyz' in page.locator('#startBatch').inner_text()
        page.locator('#initialFiles .role:not(.readChoice)').last.click();assert page.evaluate('s.files[3].task')
        assert '.doc' in page.locator('#upload').get_attribute('accept').split(',')
        if os.getenv('TEST_DOC'):
            for i,selector in enumerate(['#briefUpload','#resources']):
                with page.expect_file_chooser() as picker:
                    page.locator(selector).click()
                picker.value.set_files(os.environ['TEST_DOC'])
                page.locator('#initialFiles .file').nth(4+i).wait_for()
                f=page.evaluate('s.files.at(-1)');assert f['count']>0 and f['task']==(i==0),f
                print(selector,'DOC chunks',f['count'])
        page.locator('#begin').click()
        if os.getenv('TEST_DOC'):
            page.locator('#source').click();page.locator('#content pre').filter(has_text='DOC 正文').wait_for()
            assert os.getenv('TEST_DOC_EXPECTED','DOC 正文') in page.locator('#content pre').inner_text()
            page.locator('#close').click()
        assert not page.locator('iframe').count()
        assert '学校模板.docx' in page.locator('#projectTemplate').inner_text()
        page.locator('#ledger').click()
        page.locator('#costAmount').fill('360.25');page.locator('#addCost').click()
        page.get_by_text('转已付',exact=True).click()
        page.locator('#costStep').select_option('cad');page.locator('#costKind').select_option('加工')
        page.locator('#costAmount').fill('500');page.locator('#addCost').click()
        page.locator('#saveMoney').click();page.locator('#dialog').wait_for(state='hidden')
        assert '1,139.75' in page.locator('#budgetBar').inner_text()
        page.locator('#budgetBar').screenshot(path='budget-test.png')
        page.locator('nav button').filter(has_text='选型与说明书').click()
        with page.expect_response(lambda x:x.url.endswith('/run')) as word:
            page.locator('#run').click()
        report=word.value.json();assert 'data' in report,report
        assert '1139.75' in report['data']['history'][-1]['balances']
        assert any(f.startswith('套用模板-') for f in report['data']['history'][-1]['outputs'])
        assert list(output.rglob('套用模板-*.docx'))
        page.locator('nav button').filter(has_text='夹持力验证').click()
        with page.expect_response(lambda x:x.url.endswith('/run')) as custom:
            page.locator('#run').click()
        assert '任务-夹持力验证.docx' in custom.value.json()['data']['history'][-1]['outputs']
        page.locator('nav button').filter(has_text='总体方案').click()
        with page.expect_response(lambda x:x.url.endswith('/run')) as response:
            page.locator('#run').click()
        result=response.value.json();assert 'data' in result,result
        data=result['data'];assert data['p']['kind']=='custom' and 'rpm' not in data['p']
        assert any('创新对照' in f for f in data['history'][-1]['outputs'])
        for step,skill,suffix in [('答辩 PPT','pptx','.pptx'),('毕业论文','docx','.docx')]:
            page.locator('nav button').filter(has_text=step).click()
            assert skill in page.evaluate('current().skills')
            with page.expect_response(lambda x:x.url.endswith('/run')) as output:
                page.locator('#run').click()
            assert any(x.endswith(suffix) for x in output.value.json()['data']['history'][-1]['outputs'])
        page.locator('#new').click();page.locator('#subject').fill('曲柄滑块试验台')
        assert page.locator('#totalCost').input_value()==''
        page.locator('#pickPlan').select_option(label='夹具设计流程');assert '夹持力验证' in page.locator('#overview').inner_text()
        page.locator('#pickPlan').select_option('auto')
        page.locator('#mode').select_option('slider');page.locator('[data-tier="1"]').click()
        page.locator('#begin').click()
        page.frame_locator('iframe').locator('canvas').first.wait_for()
        page.screenshot(path='studio-test.png')
        page.set_default_timeout(9000)
        page.frame_locator('iframe').locator('canvas').first.wait_for()
        page.locator('#msg').fill('行程改为70')
        for i in range(8):
            page.locator('nav button').nth(i).click()
            if i==5:
                page.locator('#special input').first.check()
            if i==6:
                page.wait_for_timeout(500)
                page.frames[-1].evaluate('window.__film.seek(1.2)')
                assert page.frames[-1].evaluate('W>600 && H>200')
                page.screenshot(path='film-test.png')
                page.frames[-1].evaluate('window.__film.seek(15)')
                page.screenshot(path='detail-test.png')
                rec=page.frame_locator('iframe').locator('#rec')
                full=os.getenv('FULL_FILM')
                with page.expect_download(timeout=90000 if full else 10000) as capture:
                    rec.click()
                    if not full:
                        page.wait_for_timeout(2000);rec.click()
                data=capture.value.path().read_bytes()
                assert data.startswith(bytes.fromhex('1a45dfa3')) and len(data)>10000
                print('WebM',len(data))
                if full:
                    capture.value.save_as('example.webm')
            with page.expect_response(lambda x:x.url.endswith('/run'),timeout=30000) as r:
                page.locator('#run').click()
            result=r.value.json()
            assert 'data' in result,result.get('error')
            print(i,result['data']['history'][-1]['outputs'])
            assert result['data']['p']['stroke']==70
        page.locator('#models').click();page.locator('#no').check();assert page.locator('#per').is_visible();page.locator('#close').click()
        page.reload(wait_until='networkidle');page.locator('#projects').click();page.locator('#content button').filter(has_text='曲柄滑块试验台').click();page.locator('#history').click();assert page.locator('#content details').count()==8
        assert not errors,errors
        browser.close()


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1].endswith('.exe'):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            proc=subprocess.Popen([sys.argv[1],'--test'],env={**os.environ,'MECH_HOME':temp})
            try:
                path=Path(temp)/'test.url.txt'
                for _ in range(300):
                    if proc.poll() is not None:
                        raise RuntimeError(f'程序提前退出：{proc.returncode}')
                    if path.exists() and path.stat().st_size:
                        break
                    time.sleep(.1)
                url=path.read_text('utf8')
                check(url)
            finally:
                from urllib.request import Request,urlopen
                if path.exists():
                    urlopen(Request(url+'exit',b'{}',{'Origin':url.rsplit('/',2)[0],'X-Studio':'1'}),timeout=5).close()
                proc.wait(timeout=15)
    elif len(sys.argv)>1:
        check(sys.argv[1])
    else:
        with tempfile.TemporaryDirectory() as temp:
            os.environ['MECH_HOME']=temp
            import app
            url=app.start()
            threading.Thread(target=app.server.serve_forever,daemon=True).start()
            try:
                check(url)
            finally:
                app.server.shutdown()
