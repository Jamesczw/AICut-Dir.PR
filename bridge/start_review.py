import subprocess,sys,time,json,urllib.request,webbrowser
from pathlib import Path
from setup_director import ensure_desk
ensure_desk()
url='http://127.0.0.1:18719/'
get=urllib.request.build_opener(urllib.request.ProxyHandler({})).open
def ready():
    try:
        with get(url+'health',timeout=2) as r:
            return json.load(r).get('service')=='AI-Cut-Director'
    except (OSError,ValueError):return False
if not ready():
    import os
    log=Path(os.environ['APPDATA'])/'AIcutDirector/startup.log'
    with log.open('ab') as f:
        proc=subprocess.Popen([sys.executable,'-B',str(Path(__file__).with_name('review.py')),'18719'],stdin=subprocess.DEVNULL,stderr=f,stdout=f,creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(40):
        if ready() or proc.poll() is not None:break
        time.sleep(.25)
    if not ready():sys.exit('Startup failed. See '+str(log))
print(url)
if '--check' not in sys.argv:webbrowser.open(url)
