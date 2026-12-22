"""Prepare a pre-edit review directory for an existing Director project."""
import json,sys
from pathlib import Path
p=Path(sys.argv[1]).resolve(strict=True)
s=json.loads((p/'director.json').read_text(encoding='utf8'))
if s['stage']>4:raise SystemExit('Use the actual cut and tracks.json for stages 05–09')
d=p/'前期审片'
d.mkdir(exist_ok=True)
t=d/'tracks.json'
if not t.exists():
 t.write_text(json.dumps(dict(name=p.name,review=str(p/s['version']),video=[[]],audio=[],fps=25,frames=0,preflight=True),ensure_ascii=False),encoding='utf8')
print(d)
