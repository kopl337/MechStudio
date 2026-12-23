"""MechStudio local desktop host. Only listen on an ephemeral loopback port."""
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import engine
import scope
import word_template
import budget
import destinations
import materials
import progress
import constraints
import context_manager as ctx
import memory
import books
from progress import emit

def choose_home(candidates):
    failures=[]
    for base in dict.fromkeys(candidates):
        try:
            for path in (base,base/'projects',base/'skills',base/'WindowProfile'):
                path.mkdir(parents=True,exist_ok=True)
                # NamedTemporaryFile retries access errors on Windows. Probe once.
                probe=path/('.mech-write-'+secrets.token_hex(12))
                fd=os.open(probe,os.O_CREAT|os.O_EXCL|os.O_WRONLY|getattr(os,'O_TEMPORARY',0))
                try:
                    os.write(fd,b'1')
                finally:
                    os.close(fd)
                    if not hasattr(os,'O_TEMPORARY'):
                        probe.unlink()
            return base
        except OSError as exc:
            failures.append(f'{base}：{exc}')
    raise OSError('无法写入项目目录。请将软件完整解压到可写文件夹，或设置 MECH_HOME 指向可写目录。\n\n'+'\n'.join(failures))


def storage():
    override=os.getenv('MECH_HOME')
    if override:
        return choose_home([Path(override).absolute()])
    folder=Path(sys.executable).parent if getattr(sys,'frozen',False) else engine.BASE
    legacy=Path.home()/'MechStudio'
    candidates=[]
    try:
        if (legacy/'projects').is_dir() or (legacy/'skills').is_dir():
            candidates.append(legacy)
    except OSError:
        pass
    candidates.append(folder/'UserData')
    for var in ('LOCALAPPDATA','APPDATA'):
        if os.getenv(var):
            candidates.append(Path(os.environ[var])/'MechStudio')
    return choose_home(candidates)

TOKEN = secrets.token_urlsafe(30)
LOCK = threading.RLock()
last_seen = time.monotonic()


def dump(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
    tmp.replace(path)


def project(pid):
    if not re.fullmatch('[a-f0-9]{16}',pid):
        raise ValueError('项目编号无效')
    root=DATA/pid
    root.mkdir(exist_ok=True)
    return root


def skills():
    found={}
    for parent in [SKILLS,engine.BUNDLED,Path.home()/'.dsh'/'skills']:
        for f in parent.glob('*/SKILL.md'):
            if parent in (SKILLS,engine.BUNDLED) or f.parent.name in ['machine-skill','machine','solidworks-automation','solidworks-vibecad','autocad-automation','solidworks-engineering-drawing']:
                found.setdefault(f.parent.name,f)
        if parent==SKILLS:
            found.update({f.name:f for f in parent.glob('*.md')})
    cae=engine.BUNDLED/'CAE-Agent-Hub'
    if cae.is_dir():
        for f in cae.glob('*/SKILL.md'):
            found.setdefault(f.parent.name,f)
    return found


def load(root):
    return engine.normalize(json.loads((root/'project.json').read_text('utf8')))


def save(root,state):
    data={k:state[k] for k in ['p','steps','history','files','current']}
    data['reportTemplate']=state.get('reportTemplate')
    data['budget']=state.get('budget')
    data['outputKey']=state.get('outputKey')
    data['pictures']=state.get('pictures',{})
    data['drafts']=state.get('drafts',{})
    for key in ('memory','stale','compact'):
        if key in state:data[key]=state[key]
    budget.snapshot(data['budget'],{'id':state['current']})
    dump(root/'project.json',data)


def templates():
    path=HOME/'templates.json'
    return json.loads(path.read_text('utf8')) if path.exists() else {}


def save_template(route, body):
    name=body['name'].strip()
    if not name or len(name)>80 or name in ('__proto__','constructor','prototype'):
        raise ValueError('模板名称无效')
    items=templates()
    if route=='templateDelete':
        items.pop(name,None)
    else:
        steps=[]
        seen=set()
        for t in body['steps']:
            key=t['id']
            if not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}',key) or key in seen or key in ('__proto__','constructor','prototype'):
                raise ValueError('步骤 ID 无效或重复')
            seen.add(key)
            if not t['name'].strip() or t.get('format','md') not in ('md','txt','docx'):
                raise ValueError('请检查步骤名称和格式')
            steps.append(dict(id=key,name=t['name'].strip(),enabled=bool(t['enabled']),
                              skills=[str(x) for x in t.get('skills',[])],prompt=str(t.get('prompt','')),
                              criteria=str(t.get('criteria','')),format=t.get('format','md')))
        if not any(t['enabled'] for t in steps):
            raise ValueError('至少启用一个步骤')
        items[name]=steps
    dump(HOME/'templates.json',items)
    return items


def action(route,body):
    if route in ('templateSave','templateDelete'):
        return save_template(route,body)
    if route=='ping':
        return True
    if route=='exit':
        threading.Thread(target=server.shutdown,daemon=True).start()
        return True
    if route=='list':
        projects=[]
        for f in sorted(DATA.glob('*/project.json'),key=lambda x:x.stat().st_mtime,reverse=True):
            try:
                projects.append([f.parent.name,load(f.parent)['p']['title']])
            except (KeyError,ValueError,OSError):
                continue
        found=skills()
        return dict(projects=projects,skills=list(found),builtins=[n for n,f in found.items() if f.is_relative_to(engine.BUNDLED)],path=str(SKILLS),projectsPath=str(DATA),templates=templates(),levels=scope.LEVELS)
    if route=='openBundle':
        os.startfile(engine.BUNDLED)
        return True
    root=project(body['id'])
    if route=='books':return books.action(root,body)
    if route=='impact':return memory.impact(body['before'],body['after'],body['steps'])
    if route=='picturePreview':
        return materials.data_url('image/jpeg',constraints.picture(root,body['uid']).read_bytes())
    if route=='preflight':
        state=body['state']
        steps=[t for t in state['steps'] if t['enabled'] and t['id'] in body['steps']]
        return constraints.scope(root,state,body['endpoint'],steps,skills())
    if route=='pagePreview':
        return materials.preview(root,body['file'],body['page'],body.get('password'))
    if route=='pickOutput':
        selected=destinations.pick_folder()
        if selected is None:return None
        return str(selected)
    if route=='confirmOutput':
        selected=Path(body['path'].strip().strip('"'))
        if not selected.is_absolute() or str(selected).startswith('\\\\'):
            raise ValueError('请输入磁盘上的完整文件夹路径，例如 D:\\机械课设')
        try:
            return destinations.register(root,selected,body.get('title',''))
        except PermissionError:
            raise ValueError('此文件夹没有写入权限，请选择你有权写入的其他文件夹。') from None
        except FileNotFoundError:
            raise ValueError('找不到此文件夹，请先创建或重新选择。') from None
    if route=='load':
        state=load(root)
        state['outputPath']=destinations.locations(root).get(state.get('outputKey'))
        return state
    if route=='open':
        if body.get('skills'):
            dest=SKILLS
        else:
            if body.get('version'):
                dest=destinations.version_path(root,body['version'])
            else:
                dest=destinations.directory(root,body.get('outputKey'))
                dest.mkdir(exist_ok=True)
            if not dest.is_dir():raise ValueError('找不到该版本目录，文件可能已被移动')
        os.startfile(dest)
        return True
    s=body['state']; p=s['p']
    if route=='save':
        save(root,s)
        return True
    if route=='preview':
        engine.validate(p)
        if s['current']=='route':
            return engine.diagram(p)
        if s['current']=='report':
            from engineering import calculate
            return calculate(p)
        if s['current']=='analysis':
            import mechanics
            return mechanics.preview(p)
        return engine.scene(p)
    step=next(t for t in s['steps'] if t['id']==s['current'])
    if route=='run' and body.get('cfg'):
        verified=constraints.scope(root,s,body['cfg']['url'].strip(),[step],skills())
        if body.get('approval')!=verified['scopes'][step['id']]:
            raise ValueError('授权范围已变化，请重新核对本步骤权限。')
    emit('检查本步骤的任务书和参考资料')
    files,parts,notes_in=materials.prepare(root,s,route=='run' and bool(body.get('cfg')),body.get('passwords'))
    for note in notes_in:emit(note,'file')
    if route=='sources':
        return '\n'.join(notes_in)+'\n\n'+engine.context(files,engine.STAGES.get(step['id'],'')+step['prompt']+p['idea']+body.get('message',''))
    if route not in ('run','context') or not step['enabled']:
        raise ValueError('请启用当前步骤')
    pics=constraints.images(s,step['id'])
    if route=='run' and body.get('cfg') and pics:
        constraints.attach(root,s,parts)
        for img in pics:
            notes_in.append('约束图片 · '+img['name']);emit(notes_in[-1],'file')
    available=skills()
    notes=[]
    for name in step['skills']:
        if name not in available:
            raise ValueError('技能已移除，请更新选择：'+name)
        notes.append(name+'\n'+available[name].read_text('utf8')[:6500])
        emit('已读取技能 · '+name,'skill')
    version=datetime.now().strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(3)
    folder=destinations.directory(root,s.get('outputKey'))/version
    cfg=body.get('cfg')
    before=p.copy();stats={}
    message=body['message']
    if route=='context':
        return engine.run(p,step,folder,files,'\n'.join(notes)[:18000],cfg,message,'',budget.snapshot(s.get('budget'),step),state=s,preview=True)
    info=s.get('reportTemplate') if step['id']=='report' else None
    if info:emit('准备说明书模板')
    template=word_template.resolve(root,info) if info else None
    if template and p['kind']=='custom':step={**step,'format':'docx'}
    balances=budget.snapshot(s.get('budget'),step)
    answer=engine.run(p,step,folder,files,'\n'.join(notes)[:18000],cfg,message,'',balances,parts,state=s,stats=stats)
    if pics and not cfg:answer='离线模式未识别约束图片，图片已保留在本步骤。\n'+answer
    if notes_in:
        record=('本次模型请求的资料（不代表模型已读懂全部内容）' if cfg else '离线执行，未发送附件；视觉和原件模式的 PDF 未参与推理')+'\n'+'\n'.join(notes_in)
        (folder/'资料使用记录.txt').write_text(record,'utf8')
        if not cfg and any(f.get('pages') and materials.mode_for(f,s['current']) in ('images','file') for f in s['files']):
            answer='离线模式未读取 PDF 图像或整份 PDF，请启用支持相应输入的模型。\n'+answer
    if template:
        emit('套用说明书模板')
        generated=next(folder.glob('*.docx'))
        word_template.apply(template,generated,p['title'])
        answer+='\n模板：'+info['name']+(' · 已插入正文占位段' if info['marker'] else ' · 未设正文占位段，已在模板末尾另起一页')
    entry=dict(step=step['id'],name=step['name'],message=message,answer=answer,version=version,model=cfg['model'] if cfg else '本地模板',outputs=[str(f.relative_to(folder)) for f in folder.rglob('*') if f.is_file()])
    entry['balances']=balances
    entry['params']=p.copy()
    entry['memorySnapshot']={k:s.get('memory',{}).get(k,[]) for k in ('items','locks')}
    entry['context']=stats
    entry['summary']=ctx.digest(entry)
    if before!=p:
        s.setdefault('memory',{}).setdefault('revisions',[]).append(dict(version=version,name='生成修改前',params=before))
    affected=memory.impact(before,p,s['steps'])
    s['stale']=sorted((set(s.get('stale',[]))|set(affected))-{step['id']})
    if affected:emit('参数变更 · 请检查关联步骤的待复核标记')
    entry['pictures']=pics
    s.setdefault('drafts',{}).pop(step['id'],None)
    entry['outputKey']=s.get('outputKey')
    for name in entry['outputs']:emit(name,'output')
    emit('保存项目与历史版本')
    if body.get('_trace') is not None:entry['trace']=list(body['_trace'])
    s['history'].append(entry)
    save(root,s)
    return s


class Handler(BaseHTTPRequestHandler):
    def live(self,body):
        self.send_response(200)
        self.send_header('Content-Type','application/x-ndjson; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Connection','close')
        self.end_headers()
        self.close_connection=True
        started=time.monotonic();trace=[]
        body['_trace']=trace
        def send(kind,value):
            event=dict(kind=kind,value=value,ms=round((time.monotonic()-started)*1000))
            if kind not in ('delta','result','error'):trace.append(event)
            self.wfile.write((json.dumps(event,ensure_ascii=False)+'\n').encode())
            self.wfile.flush()
        token=progress.sink.set(send)
        try:
            emit('本机已接收任务')
            result=action('run',body)
            send('result',result)
        except (ConnectionResetError,BrokenPipeError):
            pass
        except Exception as exc:
            send('error',str(exc)[:450] or '执行失败，请检查输入。')
        finally:
            progress.sink.reset(token)

    def log_message(self,*args):
        pass

    def reply(self,data,mime='application/json',code=200):
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-src 'self' blob:; object-src 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.headers.get('Host')==self.server.host and self.path.startswith('/'+TOKEN+'/')

    def do_GET(self):
        if self.path=='/favicon.ico':
            return self.reply(b'','image/x-icon',204)
        name=self.path.split('/')[-1] or 'index.html'
        types={'index.html':'text/html','app.js':'text/javascript','style.css':'text/css','studio.css':'text/css','studio.js':'text/javascript','flow.js':'text/javascript','flow.css':'text/css','live.js':'text/javascript','live.css':'text/css'}
        types.update({'memory.js':'text/javascript','books.js':'text/javascript','context.js':'text/javascript','context.css':'text/css'})
        if not self.allowed() or name not in types:
            return self.send_error(404)
        self.reply((engine.BASE/name).read_bytes(),types[name])

    def do_POST(self):
        global last_seen
        if not self.allowed() or self.headers.get('Origin')!='http://'+self.server.host or self.headers.get('X-Studio')!='1':
            return self.send_error(403)
        last_seen=time.monotonic()
        try:
            size=int(self.headers['Content-Length'])
            if not 0<size<=64*1024**2:
                raise ValueError('单次提交上限 64 MB')
            raw=self.rfile.read(size)
            route=self.path.split('/')[-1]
            if route=='live':return self.live(json.loads(raw))
            if route=='picture':
                result=constraints.store(project(self.headers['Project']),unquote(self.headers['File-Name']),raw)
            elif route=='video':
                root=project(self.headers['Project'])
                if not raw.startswith(bytes.fromhex('1a45dfa3')):raise ValueError('视频格式无效')
                target=destinations.directory(root,self.headers.get('Output-Key'))/'演示视频'
                target.mkdir(parents=True,exist_ok=True)
                path=target/(datetime.now().strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(3)+'.webm')
                with path.open('xb') as stream:stream.write(raw)
                result=str(path)
            elif route=='reportTemplate':
                result=word_template.register(project(self.headers['Project']),unquote(self.headers['File-Name']),raw)
            elif route=='upload':
                root=project(self.headers['Project'])
                name=unquote(self.headers['File-Name'])
                result=materials.store(root,name,raw,unquote(self.headers.get('Pdf-Password','')))
            else:
                with LOCK:
                    result=action(route,json.loads(raw))
            response={'data':result}
        except Exception as e:
            response={'error':str(e)[:450] or '操作未完成，请检查输入'}
        last_seen=time.monotonic()
        self.reply(json.dumps(response,ensure_ascii=False).encode())


def start():
    global server, HOME, DATA, SKILLS
    HOME=storage()
    os.environ['MECH_HOME']=str(HOME)
    DATA=HOME/'projects'
    SKILLS=HOME/'skills'
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server.host='127.0.0.1:'+str(server.server_port)
    return f'http://{server.host}/{TOKEN}/'


def watch():
    while True:
        time.sleep(30)
        if time.monotonic()-last_seen>240:
            server.shutdown()
            return


def desktop(url,check=False):
    here=Path(sys.executable).parent if getattr(sys,'frozen',False) else engine.BASE
    binary=here/'desktop'/'MechStudio.Window.exe' if getattr(sys,'frozen',False) else here/'desktop'/'bin'/'MechStudio.Window.exe'
    if not binary.is_file():
        raise FileNotFoundError('缺少机序窗口组件，请完整解压软件并保留 desktop 目录。')
    thread=threading.Thread(target=server.serve_forever,args=(0.1,),daemon=True)
    thread.start()
    try:
        env=os.environ.copy()
        for key in ('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS','WEBVIEW2_USER_DATA_FOLDER','WEBVIEW2_BROWSER_EXECUTABLE_FOLDER'):
            env.pop(key,None)
        if getattr(sys,'frozen',False):
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        command=[str(binary),url,str(HOME/'WindowProfile'),str(os.getpid())]
        if check:command.append('--check')
        proc=subprocess.Popen(command,cwd=binary.parent,env=env)
        if check:(HOME/'port.txt').write_text(str(server.server_port),'ascii')
        return proc.wait()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


if __name__=='__main__':
    try:
        url=start()
        if '--test' not in sys.argv:
            raise SystemExit(desktop(url,'--desktop-check' in sys.argv and (HOME/'.allow-test').is_file()))
    except OSError as exc:
        if sys.platform=='win32' and '--test' not in sys.argv:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,str(exc),'机序 · 启动失败',16)
            sys.exit(1)
        raise
    threading.Thread(target=watch,daemon=True).start()
    (HOME/'test.url.txt').write_text(url,'utf8')
    server.serve_forever()
    server.server_close()
