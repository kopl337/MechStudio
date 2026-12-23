"""Self-contained PDF and browser fixtures; never access existing projects."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

import books
import materials


def sample(password=None):
    pdf = PdfWriter()
    for text in ('gear', 'gear gear', ''):
        page = pdf.add_blank_page(300, 400)
        if text:
            font = DictionaryObject({NameObject(k): NameObject(v) for k, v in (
                ('/Type', '/Font'), ('/Subtype', '/Type1'), ('/BaseFont', '/Helvetica'))})
            page['/Resources'][NameObject('/Font')] = DictionaryObject({NameObject('/F1'): font})
            stream = DecodedStreamObject()
            stream.set_data(f'BT /F1 16 Tf 10 300 Td ({text}) Tj ET'.encode())
            page[NameObject('/Contents')] = pdf._add_object(stream)
    pdf.add_outline_item('齿轮设计 Gear', 1)
    if password:
        pdf.encrypt(password)
    data = io.BytesIO()
    pdf.write(data)
    return data.getvalue()


class BookTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.f = materials.store(self.root, '自造.pdf', sample())
        self.state = dict(current='report', steps=[dict(id='report', name='校核')], files=[self.f])
        self.save()

    def save(self):
        (self.root/'project.json').write_text(json.dumps(self.state), 'utf8')

    def call(self, op, **args):
        return books.action(self.root, {'uid': self.f['id'], 'op': op, **args})

    def test_search(self):
        self.assertEqual(self.call('search', query='gear'), [])
        self.call('index')
        hits = self.call('search', query='GEAR')
        self.assertEqual([h['page'] for h in hits], [2, 1])
        self.assertEqual(hits[0]['sources'], ['目录', '正文'])
        self.assertEqual(self.call('search', query='齿轮')[0]['page'], 2)
        self.assertEqual(self.call('search', query='%_'), [])
        self.assertEqual(self.call('status')['stats'][self.f['id']]['text'], 2)
        self.call('note', page=3, note='齿轮 校核')
        self.call('index')
        self.assertEqual(self.call('search', query='齿轮 校核')[0]['page'], 3)
        self.call('clear')
        self.assertEqual(self.call('search', query='齿轮'), [])

    def test_scan(self):
        self.call('index')
        with patch.object(books, '_ocr', return_value=(None, '')):
            self.assertEqual(self.call('status')['language'], '')
            with self.assertRaisesRegex(ValueError, 'Tesseract'):
                self.call('ocr', page=3)
        with patch.object(books, '_recognize', return_value='弯 曲 强 度'):
            self.call('ocr', page=3)
        self.assertEqual(self.call('search', query='强度')[0]['sources'], ['OCR'])
        for n in (0, 4, -1, True, 1.5):
            with self.assertRaises(ValueError):
                self.call('note', page=n, note='bad')

    def test_selection(self):
        uid = self.f['id']
        chosen = {uid: [3, 2, 2]}
        changes = self.call('selection', step='report', selected=chosen)
        self.assertEqual(changes[uid], {'mode': 'images', 'span': '2,3'})
        self.f['byStep'] = {'report': changes[uid]}
        self.assertIn('PDF 页码 2,3', materials.prepare(self.root, self.state)[2][0])
        for wrong in ({uid: [0]}, {uid: [4]}, {'../bad': [1]}, {}):
            with self.assertRaises(ValueError):
                self.call('selection', step='report', selected=wrong)
        for _ in range(4):
            self.state['files'].append(materials.store(self.root, 'other.pdf', sample()))
        self.state['pictures'] = {'report': [{}]*3}
        self.save()
        with self.assertRaisesRegex(ValueError, '16'):
            self.call('selection', step='report', selected=chosen)

    def test_old_project_and_stale_index(self):
        self.call('index')
        with self.assertRaises(ValueError):
            self.call('index', uid='../bad')
        materials.path_for(self.root, self.f).write_bytes(b'not the indexed file')
        self.assertEqual(self.call('search', query='gear'), [])
        self.state['files'] = [dict(id='old', count=1)]
        self.save()
        self.assertEqual(self.call('status')['stats'], {})
        with self.assertRaises(ValueError):
            self.call('index')

    def test_locked(self):
        self.f = materials.store(self.root, 'locked.pdf', sample('pw'), 'pw')
        self.state['files'] = [self.f]
        self.save()
        path = materials.path_for(self.root, self.f)
        materials.PASSWORDS.pop(path)
        self.addCleanup(materials.PASSWORDS.pop, path, None)
        with self.assertRaises(ValueError):
            self.call('index', password='incorrect')
        self.call('index', password='pw')
        self.assertEqual(len(self.call('search', query='gear')), 2)

    @unittest.skipUnless(os.getenv('TEST_BOOKS_UI'), 'optional headless Edge test')
    def test_ui(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pl:
            browser = pl.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(offline=True)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.on('console', lambda message: print(message.text))
            page.set_default_timeout(4000)
            page.set_content('<dialog id="dialog"><div id="content"></div></dialog><div hidden id="landing"></div>')
            page.expose_function('local', lambda route, args: books.action(self.root, args) if route == 'books'
                                 else materials.preview(self.root, args['file'], args['page'], ''))
            page.evaluate('(state)=>window.s=state', self.state)
            page.add_script_tag(content='''const $=q=>document.querySelector(q),esc=String,api=local,
              current=()=>s.steps[0],running=false,importing=false,unlock=()=>'',save=async()=>{},
              showFiles=()=>{},toast=console.log,dialog=(_,html)=>{$('#content').innerHTML=html;$('#dialog').showModal()};''')
            page.add_script_tag(path=str(Path(__file__).with_name('books.js')))
            page.evaluate('openBooks()')
            page.click('#bk-index')
            page.wait_for_selector('#bk:not([inert])')
            page.fill('#bk-q', 'gear')
            page.click('#bk-find')
            page.wait_for_selector('#bk:not([inert])')
            self.assertIn('P2', page.inner_text('#bk-results'))
            page.click('[data-hit="0"]')
            page.wait_for_selector('#bk-note')
            page.check('#bk-detail [data-pick$=":2"]')
            page.check('#bk-detail [data-pick$=":3"]')
            page.click('#bk-apply')
            page.wait_for_selector('dialog', state='hidden')
            self.assertEqual(page.evaluate('s.files[0].byStep.report'), dict(mode='images', span='2,3'))
            self.assertFalse(errors)
            browser.close()
