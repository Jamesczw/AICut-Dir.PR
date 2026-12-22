from pathlib import Path
import json,sys
d=Path(sys.argv[1])
m=json.loads((d/'tracks.json').read_text(encoding='utf-8-sig'))
rows=(d/('当前回读.tsv' if (d/'当前回读.tsv').exists() else '回读.tsv')).read_text(encoding='utf-8-sig').splitlines()
target=[(key+str(i+1),a,b) for kind,key in [('video','V'),('audio','A')] for i,group in enumerate(m[kind]) for name,a,b,path in group]
real=[]
for row in rows[1:]:
 k,a,b,name,src,ok=row.split('\t')[:6]
 if ok!='online' or abs(float(src))>.02:raise SystemExit('Check source: '+row)
 real.append((k,round(float(a)*25),round(float(b)*25)))
if real!=target or rows[0].split('\t')[2]!=m['name'] or rows[0].split('\t')[4]!='1080x1920':raise SystemExit('Sequence mismatch. Inspect the readback; do not overwrite.')
print('Verified',len(real),'items',len(set(x[0] for x in real)),'tracks',max(x[2] for x in real),'frames')
