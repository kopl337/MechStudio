"""Project-local report templates. Never send template contents to a provider."""
import re
import secrets
import shutil
import subprocess
import sys
import zipfile
from copy import deepcopy
from pathlib import Path

MARK='{{正文}}'


def convert_legacy(src):
    dest=src.with_suffix('.docx')
    office=shutil.which('soffice')
    if not office:
        office=next((str(p) for p in [Path('C:/Program Files/LibreOffice/program/soffice.exe'),Path('C:/Program Files (x86)/LibreOffice/program/soffice.exe')] if p.is_file()),None)
    if office:
        result=subprocess.run([office,'--headless','--norestore','-env:UserInstallation='+(src.parent/'lo').as_uri(),'--convert-to','docx','--outdir',str(src.parent),str(src)],timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode==0 and dest.is_file():return dest
    if sys.platform!='win32':raise RuntimeError('需要 LibreOffice')
    # DispatchEx isolates this conversion from the user's open Word documents.
    import pythoncom
    from win32com.client import DispatchEx
    pythoncom.CoInitialize()
    app=doc=None
    try:
        app=DispatchEx('Word.Application')
        app.Visible=False
        app.DisplayAlerts=0
        app.AutomationSecurity=3
        old_links=app.Options.UpdateLinksAtOpen
        app.Options.UpdateLinksAtOpen=False
        doc=app.Documents.Open(str(src),ConfirmConversions=False,ReadOnly=True,AddToRecentFiles=False,Visible=False,PasswordDocument='')
        doc.SaveAs2(str(dest),FileFormat=12,AddToRecentFiles=False)
        return dest
    finally:
        try:
            if doc is not None:doc.Close(False)
        finally:
            if app is not None:
                try:
                    if 'old_links' in locals():app.Options.UpdateLinksAtOpen=old_links
                finally:app.Quit(False)
            pythoncom.CoUninitialize()


def check(path):
    from docx import Document
    try:
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist())>200*1024**2 or any('vbaproject' in n.lower() for n in z.namelist()):
                raise ValueError
        doc=Document(path)
        markers=sum(p.text.strip()==MARK for p in doc.paragraphs)
    except Exception:
        raise ValueError('模板不可用，请另存为无密码、无宏的标准 DOCX 文件后重新上传。') from None
    if markers>1:raise ValueError('模板只允许一个独立的 {{正文}} 段落。')
    return bool(markers)


def register(root,name,raw):
    ext=Path(name).suffix.lower()
    if ext not in ('.doc','.docx'):raise ValueError('仅支持 DOC 或 DOCX 说明书模板')
    uid=secrets.token_hex(8)
    directory=root/'report-templates'/uid
    directory.mkdir(parents=True)
    legacy=ext=='.doc' and not raw.startswith(b'PK')
    src=directory/('template.doc' if legacy else 'template.docx')
    src.write_bytes(raw)
    if legacy and not (raw.startswith(bytes.fromhex('d0cf11e0a1b11ae1')) or raw.startswith(b'{\\rtf')):
        raise ValueError('未识别旧版 Word 文件，请用 Word 另存为 DOCX 后导入。')
    return dict(id=uid,name=Path(name).name,legacy=legacy,marker=False if legacy else check(src))


def resolve(root,info):
    uid=info['id']
    if not re.fullmatch('[a-f0-9]{16}',uid):raise ValueError('模板编号无效')
    path=root/'report-templates'/uid/'template.docx'
    if not path.exists():
        src=path.with_suffix('.doc')
        if not src.is_file():raise ValueError('说明书模板丢失，请重新上传')
        try:
            convert_legacy(src)
        except Exception:
            raise ValueError('已保存 DOC 模板，但转换失败。请用 Word 另存为 DOCX 后在说明书模板处替换，或移除模板。') from None
    info['marker']=check(path)
    return path


def apply(template,generated,title):
    from docx import Document
    from docx.oxml.ns import qn
    target=Document(template)
    source=Document(generated)
    anchor=next((p for p in target.paragraphs if p.text.strip()==MARK),None)
    for p in list(target.paragraphs)+[p for t in target.tables for row in t.rows for cell in row.cells for p in cell.paragraphs]:
        if '{{课题名称}}' in p.text:
            if any('{{课题名称}}' in r.text for r in p.runs):
                for r in p.runs:r.text=r.text.replace('{{课题名称}}',title)
            else:p.text=p.text.replace('{{课题名称}}',title)
    if anchor is None:
        target.add_page_break()
        anchor=target.add_paragraph()
    # Only import the local generator's text and tables, never its headers or section settings.
    styles={x.style_id:x.name for x in source.styles}
    for node in source.element.body:
        if node.tag not in (qn('w:p'),qn('w:tbl')):continue
        item=deepcopy(node)
        if item.tag==qn('w:p'):
            style=item.find('.//'+qn('w:pStyle'))
            if style is not None:
                key=styles.get(style.get(qn('w:val')))
                if key and key in target.styles:style.set(qn('w:val'),target.styles[key].style_id)
            for rpr in list(item.iter(qn('w:rPr'))):
                rpr.getparent().remove(rpr)
        anchor._p.addprevious(item)
    anchor._p.getparent().remove(anchor._p)
    target.core_properties.title=title[:240]
    dest=generated.with_name('套用模板-'+generated.name)
    target.save(dest)
    Document(dest)
    return dest
