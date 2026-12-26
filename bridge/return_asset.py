import agent_host as host_agent
"""Reserve a shot output directory in an existing Codex conversation. Never writes tracks."""
import json,sys,re,urllib.request,urllib.error,os
HOST='http://127.0.0.1:18719'
class LocalOnly(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
local=urllib.request.build_opener(urllib.request.ProxyHandler({}),LocalOnly())
def reserve(shot,kind):
 if not re.fullmatch('S[0-9]+',shot) or kind not in ('image','video','audio'):raise ValueError('用法：return_asset.py S01 image|video|audio')
 headers={'X-Director':'panel','Origin':HOST}
 def call(path,body=None):
  req=urllib.request.Request(HOST+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
  try:
   with local.open(req,timeout=40) as res:return json.load(res)
  except urllib.error.HTTPError as e:
   raise ValueError(json.load(e).get('error','请检查扩展登录与活动序列')) from None
 meta=call('/active')
 if not meta.get('scope'):raise ValueError('请先打开 Premiere 扩展并保存目标序列')
 if host_agent.origin():
  import mcp,project_chat,contexts
  a=mcp.active()
  if not a or contexts.key(*a[:2])!=meta['scope']:raise ValueError('当前序列已切换，请核对再回传')
  project_chat.bind(a[0],host_agent.origin())
 headers['X-Scope']=meta['scope'];headers['X-Review']=call('/session')['token']
 version=call('/flow')['version']
 state=call('/studio',dict(op='get',version=version))
 matches=[j for j,c in enumerate(state['shots']) if c['id']==shot]
 if not state['shots'] and shot=='S01':matches=[0]
 if len(matches)!=1:raise ValueError('当前序列不能唯一匹配镜号，请核对脚本')
 return call('/relay',dict(op='reserve',index=matches[0],shot=shot,kind=kind,rev=state['rev'],version=version))
if __name__=='__main__':
 try:
  if len(sys.argv)!=3:raise ValueError('用法：return_asset.py S01 image|video|audio')
  print(json.dumps(reserve(*sys.argv[1:]),ensure_ascii=False))
 except (ValueError,OSError) as e:raise SystemExit(str(e))
