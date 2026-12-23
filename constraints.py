"""Step illustrations and per-session approval scopes."""
import io
import re
import secrets
import hashlib
import tempfile
from urllib.parse import urlsplit
from PIL import Image,ImageOps
import materials
import destinations


def picture(root,uid):
    if not re.fullmatch('[0-9a-f]{16}',uid):raise ValueError('图片编号无效')
    return root/'instructions'/(uid+'.jpg')


def store(root,name,raw):
    if len(raw)>12*1024**2:raise ValueError('单张图片不能超过 12 MB')
    try:
        with Image.open(io.BytesIO(raw)) as src:
            if src.format not in ('PNG','JPEG','WEBP') or src.width*src.height>32000000:raise ValueError
            im=ImageOps.exif_transpose(src).convert('RGBA')
            im.thumbnail((2200,2200),Image.Resampling.LANCZOS)
            flat=Image.new('RGB',im.size,'white');flat.paste(im,mask=im.getchannel('A'))
    except Exception:
        raise ValueError('请使用有效的 PNG、JPEG 或 WebP 图片，最多 3200 万像素') from None
    uid=secrets.token_hex(8);path=picture(root,uid);path.parent.mkdir(exist_ok=True)
    flat.save(path,'JPEG',quality=93,subsampling=0)
    return dict(id=uid,name=re.split(r'[/\\]',name)[-1][:100],size=path.stat().st_size)


def images(state,step):
    rows=state.get('pictures',{}).get(step,[])
    if len(rows)>6:raise ValueError('每步最多 6 张约束图片')
    return rows


def attach(root,state,parts):
    rows=images(state,state['current'])
    if not rows:return
    if len(rows)+sum(p['type']=='image_url' for p in parts)>materials.MAX_IMAGES:
        raise ValueError('页面图片与约束图片合计超过 16 张，请减少图片或 PDF 页数')
    used=sum(len(p['image_url']['url']) if p['type']=='image_url' else len(p['file']['file_data']) if p['type']=='file' else 0 for p in parts)
    for i,row in enumerate(rows,1):
        url=materials.data_url('image/jpeg',picture(root,row['id']).read_bytes());used+=len(url)
        if used>materials.LIMIT*4//3:raise ValueError('资料和图片合计超过 32 MB')
        parts.extend([{'type':'text','text':f'本步设计约束图 {i}：{row["name"]}。结合用户要求解释图示，不确定的尺寸请询问。'},
                      {'type':'image_url','image_url':{'url':url}}])


def scope(root,state,endpoint,steps,skills):
    u=urlsplit(endpoint)
    if not u.hostname or u.username or u.query or u.fragment or not (u.scheme=='https' or (u.scheme=='http' and u.hostname in ('127.0.0.1','localhost','::1'))):
        raise ValueError('请检查模型地址，外部接口必须使用 HTTPS')
    dest=destinations.directory(root,state.get('outputKey'));dest.mkdir(exist_ok=True)
    tmp=dest/('.check-'+secrets.token_hex(12))
    with tmp.open('xb') as probe:probe.write(b'1')
    tmp.unlink()
    result={}
    for step in steps:
        sid=step['id'];items=[];image_count=0;attachment_size=0
        mem=state.get('memory') or {}
        items.append(('记忆',mem.get('locks',[]),[x for x in mem.get('items',[]) if x.get('step') in ('',None,sid)]))
        for f in state['files']:
            mode=materials.mode_for(f,sid)
            if mode=='off':continue
            span=f.get('byStep',{}).get(sid,{}).get('span',f.get('span','1')) if mode in ('images','text') and f.get('pages') else ''
            if span:
                nums=materials.page_numbers(span,f['pages'])
                if mode=='images':image_count+=len(nums)
            path=materials.path_for(root,f) if f.get('original') else root/(f['id']+'.json')
            if not path.is_file():raise ValueError('资料丢失：'+f['name'])
            if mode=='file':attachment_size+=path.stat().st_size
            items.append(('file',f['id'],mode,span,path.stat().st_mtime_ns))
        for img in images(state,sid):
            path=picture(root,img['id'])
            if not path.is_file():raise ValueError('图片丢失，请移除或重新添加：'+img['name'])
            image_count+=1;attachment_size+=path.stat().st_size
            items.append(('image',img['id'],path.stat().st_mtime_ns))
        if image_count>materials.MAX_IMAGES:raise ValueError(step['name']+'：页图和约束图超过 16 张，请先减少选页或图片。')
        if attachment_size>materials.LIMIT:raise ValueError(step['name']+'：附件超过 32 MB，请减少附件。')
        for name in step['skills']:
            if name not in skills:raise ValueError('请重新选择缺失的技能：'+name)
            items.append(('skill',name,hashlib.sha256(skills[name].read_bytes()).hexdigest()))
        result[sid]=hashlib.sha256(repr((root.name,endpoint,str(dest),sid,items)).encode()).hexdigest()
    return dict(scopes=result,output=str(dest))
