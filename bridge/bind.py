import agent_host as host_agent
"""Bind one local project; restart the desk after switching."""
import os,sys,json
from pathlib import Path
d=Path(sys.argv[1]).resolve(strict=True)
q=Path(os.environ['APPDATA'])/'AIcutDirector'
q.mkdir(exist_ok=True)
if (q/'request.txt').exists():raise SystemExit('Premiere request pending')
m=json.loads((d/'tracks.json').read_text(encoding='utf-8-sig'))
if m['fps']!=25 or not (m.get('preflight') or (d/'timeline.xml').exists()):raise SystemExit('Need 25fps timeline.xml')
if len(sys.argv)>2:
 exe=Path(sys.argv[2]).resolve(strict=True)
 if exe.name!='Adobe Premiere Pro.exe':raise ValueError('Premiere path')
 (q/'premiere.txt').write_text(str(exe),encoding='utf8')
if host_agent.origin():
 import project_chat
 project_chat.mark_origin(d)
(q/'root.txt').write_text(str(d),encoding='utf8')
print(d)
