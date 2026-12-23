"""Exercise the actual WebView2 host with a disposable project, never user data."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import shutil


def verify(exe):
    with tempfile.TemporaryDirectory(dir=Path.cwd(),ignore_cleanup_errors=True) as temp:
        root=Path(temp)
        (root/'.allow-test').touch()
        profile=root/'WindowProfile'
        env=dict(os.environ,MECH_HOME=str(root))
        for turn in (0,1):
            result=subprocess.run([str(exe),'--desktop-check'],env=env,timeout=45)
            for log in ('failure.txt','fatal.txt'):
                if (profile/log).exists():raise RuntimeError((profile/log).read_text('utf-8-sig'))
            assert result.returncode==0,result.returncode
            report=(profile/'smoke.txt').read_text('utf-8-sig')
            print(report)
            assert f'[true,30,{turn},true,true]' in report
            with socket.socket() as client:
                client.settimeout(2)
                assert client.connect_ex(('127.0.0.1',int((root/'port.txt').read_text('ascii'))))!=0
            files=list((root/'projects').glob('*/project.json'))
            assert len(files)==turn+1
            for f in files:
                data=json.loads(f.read_text('utf8'))
                assert data['budget']['total']==125000 and data['p']['title']=='关窗即时保存'
            print('Window closed, port released, state saved')
        shutil.copyfile(profile/'desktop.png','desktop-test.png')


if __name__=='__main__':verify(Path(sys.argv[1]).resolve())
