"""Keep project originals local. Construct multimodal input only for a confirmed step."""
import base64
import io
import json
import re
import secrets
import threading
from contextlib import closing

import engine

PDF_LOCK=threading.RLock()
PASSWORDS={}
LIMIT=32*1024**2
MAX_IMAGES=16


def pdf_open(path,password):
    import pypdfium2 as pdf
    try:
        return pdf.PdfDocument(path,password=password or None)
    except pdf.PdfiumError as exc:
        if 'password' in str(exc).lower() or getattr(exc,'err_code',None)==4:
            raise ValueError('PDF 需要正确的打开密码') from None
        raise ValueError('无法打开 PDF，请确认文件完整且格式有效') from None


def store(root,name,raw,password=''):
    uid=secrets.token_hex(8)
    name=re.split(r'[/\\]',name)[-1]
    folder=root/'originals';folder.mkdir(exist_ok=True)
    path=folder/uid
    info=dict(id=uid,name=name,original=True,size=len(raw))
    if name.lower().endswith('.pdf'):
        with PDF_LOCK,closing(pdf_open(raw,password)) as doc:
            pages=len(doc)
            if pages<1:raise ValueError('PDF 无页面')
        if password:info['name']=name.replace(password,'***')
        info.update(pages=pages,locked=bool(password),mode='images',span=f'1-{min(pages,4)}' if pages>1 else '1')
        if password:PASSWORDS[path]=password
    else:
        try:
            chunks=engine.extract(name,raw)
            info.update(count=len(chunks),mode='text')
        except ValueError as exc:
            if '未提取到文字' not in str(exc) or not name.lower().endswith(('.docx','.pptx')):raise
            info.update(count=0,mode='file')
    with path.open('xb') as f:f.write(raw)
    return info


def page_numbers(spec,total):
    result=[]
    for token in spec.replace('，',',').split(','):
        match=re.fullmatch(r'\s*(\d{1,6})(?:\s*[-–]\s*(\d{1,6}))?\s*',token)
        if not match:raise ValueError('请输入 PDF 页码，例如 2,5-8')
        a=int(match[1]);b=int(match[2] or match[1])
        if not 1<=a<=b<=total:raise ValueError(f'页码范围应在 1 至 {total} 之间')
        if b-a+1>MAX_IMAGES:raise ValueError('一次最多选 16 页，请分批读取或改选整份 PDF')
        for n in range(a,b+1):
            if n not in result:result.append(n)
            if len(result)>MAX_IMAGES:raise ValueError('一次最多选 16 页，请缩小范围')
    return result


def render(doc,n,edge=1800):
    with closing(doc[n-1]) as page:
        w,h=page.get_size()
        if min(w,h)<=0:raise ValueError('页面尺寸无效')
        with closing(page.render(scale=edge/max(w,h))) as bmp:
            out=io.BytesIO();bmp.to_pil().convert('RGB').save(out,'JPEG',quality=90)
            return out.getvalue()


def path_for(root,f):
    if not re.fullmatch('[a-f0-9]{16}',f['id']):raise ValueError('资料编号无效')
    return root/'originals'/f['id']


def data_url(kind,data):
    return 'data:'+kind+';base64,'+base64.b64encode(data).decode('ascii')


def mode_for(f,step):
    return f.get('byStep',{}).get(step,{}).get('mode',f.get('mode','text'))


def preview(root,f,n,password):
    path=path_for(root,f)
    with PDF_LOCK,closing(pdf_open(path,password or PASSWORDS.get(path))) as doc:
        if type(n) is not int or not 1<=n<=len(doc):raise ValueError('页码无效')
        if password:PASSWORDS[path]=password
        return data_url('image/jpeg',render(doc,n,1150))


def prepare(root,state,online=False,passwords=None):
    from progress import emit
    files=[];parts=[];notes=[];used=images=0
    for f in state['files']:
        path=path_for(root,f);name=f['name'];task=f.get('task',False)
        mode=mode_for(f,state['current'])
        if mode=='off':continue
        emit('准备'+('任务书' if task else '参考资料')+' · '+name)
        if not f.get('original'):
            chunks=json.loads((root/(f['id']+'.json')).read_text('utf8'))
            files.append(dict(task=task,chunks=chunks));notes.append(name+' · 旧版文字缓存');continue
        if not path.is_file():raise ValueError(name+' 原件不存在，请移除后重新导入')
        if mode=='file':
            if f.get('locked'):raise ValueError('加密 PDF 请改用逐页看图，打开密码不会发送到模型。')
            notes.append(name+' · 整份原件')
            if online:
                used+=path.stat().st_size
                if used>LIMIT:raise ValueError('附件合计超过 32 MB，请缩小页码范围或停用部分附件')
                mime={'.pdf':'application/pdf','.doc':'application/msword','.docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','.pptx':'application/vnd.openxmlformats-officedocument.presentationml.presentation'}.get('.'+name.rsplit('.',1)[-1].lower(),'text/plain')
                parts.extend([{'type':'text','text':('任务书：' if task else '参考资料：')+name},{'type':'file','file':{'filename':name,'file_data':data_url(mime,path.read_bytes())}}]);continue
            if f.get('pages') or not f.get('count'):continue
        if f.get('pages'):
            spec=f.get('byStep',{}).get(state['current'],{}).get('span',f.get('span','1'))
            nums=page_numbers(spec,f['pages'])
            notes.append(name+' · '+('视觉读图' if mode=='images' else '文字层')+' · PDF 页码 '+','.join(map(str,nums)))
            if mode=='images' and not online:continue
            password=(passwords or {}).get(f['id']) or PASSWORDS.get(path)
            with PDF_LOCK,closing(pdf_open(path,password)) as doc:
                if password:PASSWORDS[path]=password
                if mode=='images':
                    images+=len(nums)
                    if images>MAX_IMAGES:raise ValueError('本次请求合计超过 16 张页图，请分批或停用部分教材。')
                    for n in nums:
                        emit(f'渲染 PDF 第 {n} 页 · {name}','file')
                        jpeg=render(doc,n);used+=len(jpeg)
                        if used>LIMIT:raise ValueError('附件超过 32 MB，请减少选页')
                        parts.extend([{'type':'text','text':f'{"任务书" if task else "参考"}《{name}》PDF 第 {n} 页'},
                                      {'type':'image_url','image_url':{'url':data_url('image/jpeg',jpeg)}}])
                    continue
                texts=[]
                for n in nums:
                    with closing(doc[n-1]) as page,closing(page.get_textpage()) as text:
                        texts.append((f'P{n}',text.get_text_bounded()))
                if not any(t.strip() for _,t in texts):raise ValueError(name+'：选页没有文字层，请切换为视觉读图。')
                chunks=engine.chunk_pages(name,texts)
        else:
            chunks=engine.extract(name,path.read_bytes());notes.append(name+' · 文字摘录')
        files.append(dict(task=task,chunks=chunks))
    return files,parts,notes
