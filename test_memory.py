"""Synthetic fixtures only. Run directly with --ui to include the Edge smoke test."""
import sys
import unittest
from pathlib import Path

from memory import guard, impact


class MemoryTest(unittest.TestCase):
    steps = [{'id': key, 'name': '同名步骤'} for key in
             ('drawing', 'report', 'route', 'custom', 'control', 'slides')]

    def test_lock_checks_value_and_presence(self):
        locks = {'locks': ['ratio', 'rpm']}
        for after in ({}, {'ratio': 2}, {'ratio': True}, {'ratio': '1'}):
            with self.assertRaisesRegex(ValueError, 'ratio'):
                guard({'ratio': 1}, after, locks)
        guard({'ratio': 1}, {'ratio': 1.0, 'width': 10}, locks)
        guard({'rpm': 1}, {}, None)

    def test_order_and_custom_steps(self):
        steps = self.steps + [{'id': 'film', 'enabled': False}, {'id': 'report'}]
        self.assertEqual(impact({'module': 2}, {'module': 3}, steps),
                         ['drawing', 'report', 'route', 'custom', 'slides'])
        self.assertEqual(impact({'power': 1}, {'power': 2}, steps),
                         ['report', 'custom', 'control', 'slides'])

    def test_specific_and_global(self):
        self.assertEqual(impact({}, {'drawings': ['输入轴']}, self.steps), ['drawing', 'custom'])
        self.assertEqual(impact({'kind': 'gear'}, {'kind': 'slider'}, self.steps),
                         [s['id'] for s in self.steps])
        self.assertEqual(impact({'rpm': 10}, {'rpm': 10.0}, self.steps), [])
        self.assertEqual(impact({}, {'manualFlow': True}, self.steps), [])


def check_ui():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pl:
        browser = pl.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page()
        page.set_default_timeout(3000)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.set_content('<dialog><div id="content"></div></dialog>')
        page.add_script_tag(content='''
            const $=q=>document.querySelector(q), labels={rpm:'转速',width:'齿宽'}, running=false;
            const esc=x=>String(x??'').replaceAll('<','&lt;').replaceAll('"','&quot;');
            const uid=()=>String(Math.random()), toast=x=>window.notice=x, render=()=>{}, save=()=>{};
            function button(text,fn){const b=document.createElement('button');b.textContent=text;b.onclick=fn;return b}
            function option(o,v){return Object.keys(o).map(k=>`<option value="${k}" ${k===v?'selected':''}>${o[k]}</option>`).join('')}
            function dialog(t,html){$('#content').innerHTML=html;$('dialog').showModal();return $('#content')}
            const api=async path=>path==='impact'?['route','report']:{};
            const s={p:{rpm:200,width:4,title:'新'},current:'route',stale:['route'],
                steps:[{id:'route',name:'简图'},{id:'report',name:'复算'}],
                history:[{version:'V1',name:'旧',params:{rpm:100,width:3,title:'旧'},
                    memorySnapshot:{items:[{id:'old',text:'检查',kind:'待解决',step:''}]}}]};
        ''')
        page.add_script_tag(path=str(Path(__file__).with_name('memory.js').resolve()))
        page.evaluate("openMemory('<b>合成选段</b>')")

        def click(label):
            page.get_by_role('button', name=label, exact=True).first.click()

        click('保存记忆')
        assert not page.locator('#mem b').count()
        click('锁定')
        assert not page.get_by_text('编辑').count()
        click('解锁')
        click('编辑')
        page.locator('#memText').fill('模数=2')
        page.locator('#memKind').select_option('参数')
        click('保存记忆')
        click('＋ 新增记忆')
        page.locator('#memKind').select_option('参数')
        page.locator('#memStep').select_option('route')
        page.locator('#memText').fill('模数：3')
        page.once('dialog', lambda d: d.dismiss())
        click('保存记忆')
        assert page.evaluate('s.memory.items.map(x=>x.text)') == ['模数=2']
        click('取消')
        click('工程参数')
        click('锁定')
        click('版本回退')
        page.locator('summary').first.click()
        click('回退全部参数')
        assert page.evaluate('s.p.rpm===200 && notice.includes("解锁")')
        page.once('dialog', lambda d: d.dismiss())
        click('恢复此项')
        assert page.evaluate('s.p.width===4 && !s.memory.revisions.length')
        page.once('dialog', lambda d: d.accept())
        click('恢复此项')
        assert page.evaluate('s.p.width===3 && s.p.title==="新" && s.history.length===1')
        assert page.evaluate('s.stale') == ['route', 'report']
        page.locator('summary').first.click()
        page.once('dialog', lambda d: d.accept())
        click('回退全部参数')
        assert page.evaluate('s.p.width===4 && s.memory.revisions.length===2')
        page.locator('summary').last.click()
        click('恢复记忆…')
        page.once('dialog', lambda d: d.accept())
        click('确认恢复')
        click('标为已解决')
        assert page.evaluate('s.memory.items.at(-1).kind') == '已解决'
        page.once('dialog', lambda d: d.accept())
        click('删除')
        assert page.evaluate('s.memory.items.length') == 1
        assert not errors, errors
        browser.close()
        print('Memory UI smoke test passed')


if __name__ == '__main__':
    if '--ui' in sys.argv:
        sys.argv.remove('--ui')
        check_ui()
    unittest.main()
