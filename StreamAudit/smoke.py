url='http://127.0.0.1:8042/api'
import subprocess,sys,time,json,urllib.request
from app import STEPS
from pathlib import Path
import tempfile,shutil

def call(action):
    req=urllib.request.Request(url,json.dumps(dict(action=action)).encode(),{'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(req,timeout=4))

with tempfile.TemporaryDirectory() as folder:
    for f in ('app.py','server.py','index.html'):
        shutil.copy(f,folder)
    for cycle in range(2):
        proc=subprocess.Popen([sys.executable,'server.py'],cwd=folder)
        try:
            time.sleep(.6)
            assert proc.poll() is None
            assert urllib.request.urlopen(url[:-3],timeout=4).status==200
            if cycle==0:
                for action in STEPS:
                    last=call(action)
            else:
                assert call('Read')==last
                print('HTTP + restart passed')
        finally:
            proc.terminate()
            proc.wait()
