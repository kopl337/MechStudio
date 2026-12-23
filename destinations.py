"""Project-specific storage for confirmed output folders and historical versions."""
import json
import re
import secrets
from pathlib import Path


def pick_folder():
    import pythoncom
    from win32com.shell import shell, shellcon
    pythoncom.CoInitialize()
    try:
        flags=shellcon.BIF_RETURNONLYFSDIRS | 0x40  # BIF_NEWDIALOGSTYLE
        result=shell.SHBrowseForFolder(0,None,'选择项目成果的保存位置（自动建立独立项目目录）',flags)
        if not result or not result[0]:return None
        # pywin32 exposes a Unicode version on recent releases.
        fn=getattr(shell,'SHGetPathFromIDListW',shell.SHGetPathFromIDList)
        value=fn(result[0])
        return Path(value.decode('mbcs') if isinstance(value,bytes) else value)
    finally:
        pythoncom.CoUninitialize()


def locations(root):
    f=root/'destinations.json'
    return json.loads(f.read_text('utf8')) if f.exists() else {}


def register(root,base,title):
    if base is None:return None
    base=base.resolve(strict=True)
    if not base.is_dir():raise ValueError('请选择有效文件夹')
    data=locations(root)
    for key,path in data.items():
        if Path(path).parent==base and Path(path).is_dir():return dict(key=key,path=path)
    label=re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',title).strip(' .')[:32] or '项目'
    folder=base/f'机序-{label}-{root.name[:8]}'
    if folder.exists():folder=base/(folder.name+'-'+secrets.token_hex(3))
    folder.mkdir()
    key=secrets.token_hex(8)
    data[key]=str(folder)
    tmp=root/'destinations.tmp'
    tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
    tmp.replace(root/'destinations.json')
    return dict(key=key,path=str(folder))


def directory(root,key=None):
    if not key:return root/'outputs'
    path=locations(root).get(key)
    if not path or not Path(path).is_dir():raise ValueError('输出位置不可用，请连接对应磁盘或重新选择文件夹。')
    return Path(path)


def version_path(root,version):
    if not re.fullmatch(r'\d{8}-\d{6}-[a-f0-9]{6}',version):raise ValueError('版本编号无效')
    records=json.loads((root/'project.json').read_text('utf8'))['history']
    entry=next((v for v in records if v['version']==version),None)
    if not entry:raise ValueError('没有该历史版本')
    return directory(root,entry.get('outputKey'))/version
