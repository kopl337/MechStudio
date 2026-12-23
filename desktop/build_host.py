"""Build the WinForms/WebView2 host using .NET Framework on Windows x64."""
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from PIL import Image,ImageDraw

HERE=Path(__file__).resolve().parent
SDK='1.0.3405.78'
DIGEST='d035807b2aaba871e8c014759626f566e96934e6ce6f0587056ee81d5228c373'

def icon(path):
    img=Image.new('RGBA',(512,512));d=ImageDraw.Draw(img)
    d.rounded_rectangle((8,8,504,504),radius=111,fill='#163236')
    d.polygon([(256,44),(441,150),(441,362),(256,468),(71,362),(71,150)],fill='#ffb344')
    for points in [[(139,326),(139,189),(256,258),(373,189),(373,326)],[(256,258),(256,388)],[(185,143),(256,184),(327,143)]]:
        d.line(points,fill='#163236',width=40,joint='curve')
    img.save(path,sizes=[(i,i) for i in (16,20,24,32,40,48,64,96,128,256)])

def build():
    output=HERE/'bin';output.mkdir(exist_ok=True)
    dlls=['Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll']
    needed=['Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll','WebView2Loader.dll','LICENSE.txt','NOTICE.txt']
    # 已有 SDK 文件时允许离线重建宿主；缺失时才联网下载固定版本。
    if not all((output/name).is_file() for name in needed):
        archive=Path(sys.argv[1]) if len(sys.argv)>1 else output/'sdk.zip'
        if not archive.exists():urllib.request.urlretrieve(f'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{SDK}/microsoft.web.webview2.{SDK}.nupkg',archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest()!=DIGEST:raise RuntimeError('WebView2 SDK checksum mismatch')
        with zipfile.ZipFile(archive) as z:
            for name in ['lib/net462/'+d for d in dlls]+['runtimes/win-x64/native/WebView2Loader.dll','LICENSE.txt','NOTICE.txt']:
                (output/Path(name).name).write_bytes(z.read(name))
    icon(output/'MechStudio.ico')
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    args=[str(csc),'/nologo','/target:winexe','/platform:x64','/optimize+','/codepage:65001','/win32icon:MechStudio.ico','/out:MechStudio.Window.exe','/r:System.Windows.Forms.dll','/r:System.Drawing.dll']
    subprocess.run(args+['/r:'+d for d in dlls]+[str(HERE/'Window.cs')],cwd=output,check=True)

if __name__=='__main__':build()
