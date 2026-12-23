"""Project-local PDF page finder. No model calls; page numbers are one-based."""
import json
import re
import shutil
import sqlite3
import subprocess
import unicodedata
from contextlib import closing

import materials


def _ocr():
    exe = shutil.which('tesseract')
    if not exe:
        return None, ''
    try:
        out = subprocess.run([exe, '--list-langs'], capture_output=True, timeout=5,
                             check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        return None, ''
    languages = out.stdout.decode('utf8', 'replace').splitlines()
    return exe, '+'.join(k for k in ('chi_sim', 'chi_tra', 'eng') if k in languages)


def _recognize(image):
    exe, lang = _ocr()
    if not lang:
        raise ValueError('本机缺少 Tesseract 或中英文语言包，请手动标注。')
    try:
        out = subprocess.run([exe, 'stdin', 'stdout', '-l', lang], input=image,
                             capture_output=True, check=True, timeout=60,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        raise ValueError('本机 OCR 失败或超时，请手动标注。') from None
    text = out.stdout.decode('utf8', 'replace').strip()
    if not text:
        raise ValueError('未识别出文字，请手动标注。')
    return text


def _clean(text):
    text = ' '.join(unicodedata.normalize('NFKC', text).split())
    return re.sub(r'(?<=[一-鿿]) (?=[一-鿿])', '', text)


def _outline(doc):
    titles = {}
    for item in doc.get_toc():
        dest = item.get_dest()
        index = dest.get_index() if dest else None
        if index is not None and 0 <= index < len(doc):
            titles.setdefault(index + 1, []).append(_clean(item.get_title()))
    return titles


def _index(db, path, f, password, stamp):
    uid = f['id']
    with materials.PDF_LOCK, closing(materials.pdf_open(path, password or materials.PASSWORDS.get(path))) as doc:
        if len(doc) != f['pages']:
            raise ValueError('原件页数已变化，请重新导入。')
        titles = _outline(doc)
        for n in range(1, len(doc) + 1):
            with closing(doc[n-1]) as page, closing(page.get_textpage()) as text:
                content = _clean(text.get_text_bounded())
            db.execute('''INSERT INTO pages(uid,n,toc,body) VALUES(?,?,?,?)
                          ON CONFLICT(uid,n) DO UPDATE SET toc=excluded.toc,body=excluded.body''',
                       (uid, n, ' · '.join(titles.get(n, [])), content))
        if password:
            materials.PASSWORDS[path] = password
    db.execute('INSERT OR REPLACE INTO books VALUES(?,?)', (uid, stamp))


def _search(db, ids, query):
    # Literal substrings also work for Chinese, even without an FTS tokenizer.
    terms = list(dict.fromkeys(re.findall(r'\w+', unicodedata.normalize('NFKC', query[:512]).lower())))[:20]
    if not terms or not ids:
        return []
    matches = []
    # Fold once per page (SQLite lower() only folds ASCII), not once per term.
    def has_term(note, text):
        folded = (_clean(note) + ' ' + text).lower()
        return any(t in folded for t in terms)

    db.create_function('has_term', 2, has_term)
    sql = "SELECT uid,n,toc,note,body,ocr FROM pages WHERE uid=? AND has_term(note,toc||' '||body||' '||ocr)"
    for uid in ids:
        for _, n, toc, note, body, ocr in db.execute(sql, (uid,)):
            sources, snippet, score, seen = [], '', 0, set()
            for field, label, weight in [(_clean(note), '标注', 8), (toc, '目录', 6), (body, '正文', 2), (ocr, 'OCR', 2)]:
                lower = field.lower()
                found = [t for t in terms if t in lower]
                if not found:
                    continue
                sources.append(label)
                seen.update(found)
                score += sum(weight + min(3, lower.count(t)-1) for t in found)
                if not snippet:
                    start = max(0, min(lower.find(t) for t in found)-30)
                    snippet = ('…' if start else '') + field[start:start+130]
            if seen:
                matches.append(dict(uid=uid, page=n, toc=toc, snippet=snippet, sources=sources,
                                    score=score + len(seen)*10))
    return sorted(matches, key=lambda row: (-row['score'], row['page']))[:60]


def _selection(state, files, body):
    step = state['current']
    if step != body.get('step') or not any(t['id'] == step for t in state.get('steps', [])):
        raise ValueError('步骤已变化，请重新打开检索。')
    selected = body.get('selected')
    if not isinstance(selected, dict) or not selected or not selected.keys() <= files.keys():
        raise ValueError('请选择当前项目的 PDF 页面。')
    count = len(state.get('pictures', {}).get(step, []))
    changes = {}
    for uid, f in files.items():
        if uid in selected:
            pages = selected[uid]
            if not isinstance(pages, list) or not pages or any(type(n) is not int or not 1 <= n <= f['pages'] for n in pages):
                raise ValueError('选页超出 PDF 范围。')
            span = ','.join(map(str, sorted(set(pages))))
            changes[uid] = dict(mode='images', span=span)
        elif materials.mode_for(f, step) == 'images':
            span = f.get('byStep', {}).get(step, {}).get('span', f.get('span', '1'))
        else:
            continue
        count += len(materials.page_numbers(span, f['pages']))
    if count > materials.MAX_IMAGES:
        raise ValueError('本步骤的 PDF 页图与约束图片合计超过 16 张，请减少选页或停用其他教材。')
    return changes


def action(root, body):
    state = json.loads((root/'project.json').read_text('utf8'))
    files = {f['id']: f for f in state.get('files', []) if f.get('original') and f.get('pages')}
    op, uid = body.get('op', 'status'), body.get('uid')
    if op not in ('status', 'search', 'selection') and uid not in files:
        raise ValueError('找不到本项目的 PDF 原件，请重新导入。')
    stamps = {}
    for key, f in files.items():
        path = materials.path_for(root, f)
        if path.is_file():
            stat = path.stat()
            stamps[key] = f'{stat.st_size}:{stat.st_mtime_ns}'
    if op == 'selection':
        return _selection(state, {k: files[k] for k in stamps}, body)
    with closing(sqlite3.connect(root/'books.sqlite3', timeout=15)) as db, db:
        db.executescript('''CREATE TABLE IF NOT EXISTS books(uid TEXT PRIMARY KEY,stamp TEXT);
            CREATE TABLE IF NOT EXISTS pages(uid TEXT,n INTEGER,toc TEXT,body TEXT,
                note TEXT DEFAULT '',ocr TEXT DEFAULT '',PRIMARY KEY(uid,n));''')
        active = {k for k, stamp in db.execute('SELECT uid,stamp FROM books') if stamps.get(k) == stamp}
        if op == 'status':
            stats = {}
            for k in files:
                count, text, toc, notes, ocr = db.execute('''SELECT count(*),sum(body!=''),sum(toc!=''),
                    sum(note!=''),sum(ocr!='') FROM pages WHERE uid=?''', (k,)).fetchone()
                stats[k] = dict(indexed=k in active, missing=k not in stamps, pages=count,
                                text=text or 0, toc=toc or 0, notes=notes or 0, ocr=ocr or 0)
            return dict(stats=stats, language=_ocr()[1])
        if op == 'search':
            return _search(db, [k for k in files if k in active and (not uid or k == uid)], body.get('query', ''))
        if op == 'clear':
            db.execute('DELETE FROM pages WHERE uid=?', (uid,))
            db.execute('DELETE FROM books WHERE uid=?', (uid,))
            return True
        if uid not in stamps:
            raise ValueError('PDF 原件已丢失，请重新导入。')
        f = files[uid]
        path = materials.path_for(root, f)
        if op == 'index':
            db.execute('BEGIN IMMEDIATE')
            if uid not in active:
                db.execute('DELETE FROM pages WHERE uid=?', (uid,))
            _index(db, path, f, body.get('password'), stamps[uid])
            return True
        if uid not in active:
            raise ValueError('请先为此 PDF 建立或更新索引。')
        n = body.get('page')
        if type(n) is not int or not 1 <= n <= f['pages']:
            raise ValueError('请检查 PDF 页码。')
        if op == 'note':
            note = body.get('note', '')
            if not isinstance(note, str) or len(note) > 2000:
                raise ValueError('标注最多 2000 字。')
            db.execute('UPDATE pages SET note=? WHERE uid=? AND n=?', (note.strip(), uid, n))
        elif op == 'ocr':
            with materials.PDF_LOCK, closing(materials.pdf_open(path, body.get('password') or materials.PASSWORDS.get(path))) as doc:
                image = materials.render(doc, n, 2300)
            text = _clean(_recognize(image))
            db.execute('UPDATE pages SET ocr=? WHERE uid=? AND n=?', (text, uid, n))
        elif op != 'page':
            raise ValueError('未知的教材检索操作。')
        toc, note, ocr = db.execute('SELECT toc,note,ocr FROM pages WHERE uid=? AND n=?', (uid, n)).fetchone()
        return dict(toc=toc, note=note, ocr=ocr)
