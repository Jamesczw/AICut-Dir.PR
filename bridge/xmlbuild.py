import xml.etree.ElementTree as ET,json,sys
from pathlib import Path
def put(e,k,v=None,**attr):
 o=ET.SubElement(e,k,**attr)
 if v!=None:o.text=str(v)
 return o
def rate(e,data):
 fps=data.get('fps',25);r=put(e,'rate');put(r,'timebase',round(fps));put(r,'ntsc','TRUE' if abs(fps-round(fps))>.001 else 'FALSE')
def spec(e,video,data):
 if video:
  rate(e,data)
  for k,v in dict(width=data.get('size','1080x1920').split('x')[0],height=data.get('size','1080x1920').split('x')[1],anamorphic='FALSE',pixelaspectratio='square',fielddominance='none').items():put(e,k,v)
 else:put(e,'depth',16);put(e,'samplerate',48000)
def build(root):
 data=json.loads((root/'tracks.json').read_text(encoding='utf-8-sig'))
 doc=ET.Element('xmeml',version='4');s=put(doc,'sequence',id='sequence-1');put(s,'name',data['name']);put(s,'duration',data['frames']);rate(s,data)
 tc=put(s,'timecode');rate(tc,data);put(tc,'string','00:00:00:00');put(tc,'frame',0);put(tc,'displayformat','NDF')
 media=put(s,'media');num=0
 for typ in ['video','audio']:
  m=put(media,typ);vid=typ=='video'
  if not vid:put(m,'numOutputChannels',2)
  spec(put(put(m,'format'),'samplecharacteristics'),vid,data)
  for group in data[typ]:
   t=put(m,'track')
   last=0
   for name,a,b,path in group:
    assert last<=a<b<=data['frames'] and Path(path).is_file(),(a,b,path)
    last=b;num+=1;c=put(t,'clipitem',id=f'clipitem-{num}')
    if not vid:c.set('premiereChannelType','stereo')
    put(c,'name',name);put(c,'enabled','TRUE');put(c,'duration',b-a);rate(c,data)
    for k,v in [('start',a),('end',b),('in',0),('out',b-a)]:put(c,k,v)
    if vid:put(c,'alphatype','straight' if path.lower().endswith('.mov') else 'none')
    f=put(c,'file',id=f'file-{num}');put(f,'name',Path(path).name);put(f,'pathurl',Path(path).as_uri().replace('file:///','file://localhost/'));rate(f,data);put(f,'duration',b-a)
    fm=put(put(f,'media'),typ);spec(put(fm,'samplecharacteristics'),vid,data)
    if not vid:
     put(fm,'channelcount',2);st=put(c,'sourcetrack');put(st,'mediatype','audio');put(st,'trackindex',1)
   put(t,'enabled','TRUE');put(t,'locked','FALSE')
   if not vid:put(t,'outputchannelindex',1)
 ET.indent(doc);ET.ElementTree(doc).write(root/'timeline.xml',encoding='utf-8',xml_declaration=True)
 print(num)
if __name__=='__main__':build(Path(sys.argv[1]))
