"""Local review ledger. Only the agent may interpret actual user consent."""
import argparse, csv, hashlib, json, os, shutil, sys
from pathlib import Path
from datetime import datetime

ORDER = [1,3,4,5,2,6,7,8,9]
names = "分镜 旁白计时 本地匹配 生成审看 粗剪 视觉包装 混音 字幕整审 交付".split()
fields = [
"镜号 原句 画面动作 景别 预估秒 素材要求 剪点转场 动效花字 声音",
"镜号 开始秒 结束秒 台词 音频 读音说明",
"镜号 资产号 用途 候选路径 源入秒 源出秒 处理 理由与预览 生成方案 服务与外传 费用上限",
"资产号 镜号 生成文件 版本 实际费用 来源 选用意见",
"镜号 轨道 开始秒 结束秒 文件 源入秒 源出秒 备注",
"镜号 入出点 效果 参数 源工程 预览 可编辑性",
"镜号 音轨 入出点 音源 增益与淡变 授权 试听",
"镜号 开始秒 结束秒 字幕",
"交付项 路径 版本 实测结果 待验证项"]
def require(flag,msg):
    if not flag: raise ValueError(msg)
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def snapshot(folder):
    return {str(x.relative_to(folder)):digest(x) for x in sorted(folder.rglob('*')) if x.is_file()}
def table(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('project',type=Path)
    ap.add_argument('action',choices='init status submit approve revise'.split())
    ap.add_argument('--script',type=Path)
    ap.add_argument('--panel',action='store_true')
    ap.add_argument('--version')
    ap.add_argument('--note')
    ap.add_argument('--disposition',choices=['manual','skip'])
    ap.add_argument('--stage',type=int)
    ap.add_argument('--assets',nargs='+',default=[])
    a=ap.parse_args()
    root=a.project.resolve()
    file=root/'director.json'
    if a.action=='init':
        require(not file.exists() and (a.panel or a.script and a.script.is_file()),'需要新项目和已有脚本')
        root.mkdir(parents=True,exist_ok=True)
        s=dict(script=str(a.script.resolve()) if a.script else '',source_hash=digest(a.script) if a.script else '',history=[],approved={})
    else: s=json.loads(file.read_text(encoding='utf8'))
    def new(n):
        v=f'{n:02d}_{names[n-1]}_V{len(s["history"])+1:03d}'
        d=root/v
        d.mkdir()
        (d/'清单.csv').write_text(','.join(fields[n-1].split())+'\n',encoding='utf-8-sig')
        (d/'审核.md').write_text('# '+v+'\n\n',encoding='utf8')
        s.update(stage=n,version=v,state='draft')
    if a.action=='init': new(1)
    elif a.action=='status':
        print(json.dumps(s,ensure_ascii=False,indent=2))
        return
    else:
        n=s['stage']
        require(a.version==s['version'],'版本不符，请刷新状态')
        d=root/a.version
        p=d/'清单.csv'
        event=dict(at=datetime.now().isoformat(timespec='seconds'),version=a.version,action=a.action,note=a.note)
        if a.action=='submit':
            require(s['state']=='draft','只能提交草稿')
            rows=table(p)
            require(rows and list(rows[0])==fields[n-1].split() and all(None not in r and None not in r.values() and next(iter(r.values())).strip() for r in rows),'清单为空或列不匹配')
            require(len((d/'审核.md').read_text(encoding='utf8').strip().splitlines())>1,'填写审核说明')
            if n==3:
                require(len({r['资产号'] for r in rows})==len(rows) and all(r['资产号'].strip() and r['处理'] in ['本地','补充','生成','程序动效','不需要','重搜'] for r in rows),'检查资产号和处理方式')
                for r in rows:
                    if r['处理']=='生成':
                        require(all(r[k].strip() for k in ['理由与预览','生成方案','服务与外传','费用上限']),'生成计划不完整')
            if n==4: require(set(r['资产号'] for r in rows)==set(s['allowed']),'生成清单与授权不符')
            s.update(state='review',hashes=snapshot(d))
            event['hashes']=s['hashes']
        else:
            require(a.note and a.note.strip(),'记录用户实际决定')
            if a.disposition:
                require(a.action=='approve' and a.panel and n in (7,8) and s['state']=='draft','此阶段不能直接确认')
                event['disposition']=a.disposition
                s.update(state='review',hashes=snapshot(d))
            if a.action=='revise':
                k=a.stage or n
                require(k in ORDER and (k==n or str(k) in s['approved']),'不能跳阶段')
                s['history'].append(event)
                event=None
                s['approved']={i:v for i,v in s['approved'].items() if ORDER.index(int(i))<ORDER.index(k)}
                if k in (1,3): s.pop('allowed',None)
                s.pop('hashes',None)
                new(k)
            else:
                require(s['state']=='review' and snapshot(d)==s['hashes'],'未提交或审件变化，需修订重审')
                if n==3:
                    rows=table(p)
                    require(not any(r['处理'] in ['补充','重搜'] for r in rows),'待补充或重搜，请修订')
                    ids=[r['资产号'] for r in rows if r['处理']=='生成']
                    require(sorted(ids)==sorted(a.assets),'批准资产号须与生成计划完全一致')
                    s['allowed']=event['assets']=ids
                else: require(not a.assets,'仅阶段03可新增生成授权')
                s['approved'][str(n)]=a.version
                s['history'].append(event)
                event=None
                if n==9: s['state']='done'
                else:
                    s.pop('hashes')
                    new(next(k for k in ORDER if str(k) not in s['approved'] and (k!=4 or s.get('allowed'))))
        if event: s['history'].append(event)
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf8')
    os.replace(tmp,file)
    print(s['state'],root/s['version'])
if __name__=='__main__':
    try: main()
    except (ValueError,OSError,KeyError) as e: sys.exit(str(e))
