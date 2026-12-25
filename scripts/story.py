"""Local, single-book chapter history. Python 3.9+, no external packages."""
import argparse
import csv
from datetime import datetime
import hashlib
import io
import json
import re
import sqlite3
import sys
import uuid
from pathlib import Path

DIRS = ['大纲细纲', '正文存稿', '设定文档', '技能配置', '版本备份']
KEYS = 'fact person power hook time relation emotion knows reader method'.split()
DB = 'novel-v4.sqlite3'
SCHEMA = """
create table if not exists rev(id integer primary key, base integer, pos integer, mode text,
    title text, body text, digest text, meta text, source text);
create table if not exists snap(id integer primary key, parent integer, chapters text, reason text,
    created text default current_timestamp);
create table if not exists log(id integer primary key, kind text, target integer, k text, note text,
    created text default current_timestamp);
insert or ignore into snap(id,parent,chapters,reason) values(1,0,'[]','init');
"""

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)

def read(path):
    return Path(path).read_text(encoding='utf-8-sig')

def distinct(pairs):
    result={}
    for key,val in pairs:
        require(key not in result,'变化文件字段重复 '+key)
        result[key]=val
    return result

def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def save_new(path, text):
    with Path(path).open('x', encoding='utf-8', newline='') as f:
        f.write(text)

def init(root):
    root = Path(root)
    for d in DIRS:
        (root/d).mkdir(parents=True, exist_ok=True)
    for d, f, text in [('设定文档','设定总表.md','# 设定总表\n\n## 已定规则\n\n## 待核\n'),
                       ('技能配置','skill_config.json',dumps(dict(version='4.0.0', title=root.name)))]:
        p = root/d/f
        if not p.exists():
            save_new(p, text)
    with sqlite3.connect(root/DIRS[3]/DB) as db:
        db.executescript(SCHEMA)
    db.close()
    return {'工作区':str(root),'已有设定保留':True}

def files(folder):
    out = {}
    for f in Path(folder).iterdir():
        m = re.match(r'^第\s*(\d+)\s*章', f.stem)
        if not m or not f.is_file() or f.suffix.lower() not in ('.md','.txt'):
            continue
        n = int(m[1])
        require(n > 0 and n not in out, f'章号无效或重复 {n}')
        out[n] = f
    require(out, '未找到第N章.md 或 .txt')
    return sorted(out.items())

def split_title(s, title=''):
    lines = s.splitlines()
    require(s.strip(), '正文为空')
    if re.match(r'^#{1,6}\s+|^第\s*\d+\s*章(?:\s|$|[：:·-])',lines[0]):
        title = title or lines[0].lstrip('# ').strip()
        s = '\n'.join(lines[1:])
    require(s.strip(), '只有章名，缺正文')
    return re.sub(r'^第\s*\d+\s*章[\s：:·-]*','',title.strip()), s.strip()

def render(rows, fmt):
    items = [dict(num=n,title=t,body=s,word_count=len(re.sub(r'\s','',s))) for n,t,s in rows]
    if fmt == 'json':
        return json.dumps(dict(exported_at=datetime.now().isoformat(),chapter_count=len(items),chapters=items),ensure_ascii=False,indent=2)
    if fmt == 'csv':
        buf=io.StringIO(newline='')
        w=csv.DictWriter(buf,fieldnames=['num','title','word_count','body'])
        w.writeheader()
        for d in items:
            w.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v) for k,v in d.items()})
        return '\ufeff'+buf.getvalue()
    prefix = '# ' if fmt=='md' else ''
    return '\n\n'.join((prefix+'第'+str(n)+'章 '+t).rstrip()+'\n\n'+s for n,t,s in rows)+'\n'

def snapshot(db, key=None):
    row=db.execute('select id,chapters from snap '+('order by id desc limit 1' if key is None else 'where id=?'),
                   () if key is None else (key,)).fetchone()
    require(row,'快照不存在')
    return row[0],json.loads(row[1])

def advance(db, base, ids, reason):
    return db.execute('insert into snap(parent,chapters,reason) values(?,?,?)',(base,dumps(ids),reason)).lastrowid

def get(db, rid, body=True):
    cols='id,base,pos,mode,title,digest,meta,source'+(',body' if body else '')
    row=db.execute('select '+cols+' from rev where id=?',(rid,)).fetchone()
    require(row,'版本不存在')
    obj=dict(row)
    obj['meta']=json.loads(obj['meta'])
    if body:
        require(obj['digest']==digest(obj['body']),f'版本 {rid} 内容校验失败')
    return obj

def stage(db, base, ids, title, body, meta, pos=None, mode='append', source=''):
    title,body=split_title(body,title)
    if pos is None:
        pos=len(ids)+1
    require(1<=pos<=len(ids)+(mode!='replace'),'目标章号越界')
    require(isinstance(meta,dict) and set(meta)<=set(KEYS+['summary','depends']), '变化文件键名错误')
    require(isinstance(meta.get('summary',''),str),'summary 应为文本')
    for key in KEYS:
        group=meta.get(key,{})
        require(isinstance(group,dict),key+' 应为对象')
        for name,v in group.items():
            require(name.strip() and isinstance(v,list) and len(v)==2 and all(isinstance(x,str) and x.strip() for x in v),key+' 格式为 {"名称":["变化","原文短语"]}')
            require(v[1] in body, key+' 缺原文证据 '+v[1])
    dep=meta.pop('depends',[])
    require(isinstance(dep,list) and all(type(n) is int and 0<n<pos for n in dep),'depends 只收更早章号')
    meta['refs']=[ids[n-1] for n in sorted(set(dep))]
    return db.execute('insert into rev(base,pos,mode,title,body,digest,meta,source) values(?,?,?,?,?,?,?,?)',
        (base,pos,mode,title,body,digest(body),dumps(meta),source)).lastrowid

def preview(ids, rev):
    out=list(ids)
    i=rev['pos']-1
    out[i:i+(1 if rev['mode']=='replace' else 0)]=[rev['id']]
    return out

def impact(db,ids,rev):
    """Compare derived facts without adopting or copying entire chapters."""
    after=preview(ids,rev)
    before=state(db,ids)
    proposed=state(db,after)
    changes={}
    for k in KEYS:
        a=before['views'].get(k,{})
        b=proposed['views'].get(k,{})
        for label in sorted(set(a)|set(b)):
            old,new=a.get(label),b.get(label)
            if old and new and old[0]==new[0] and old[2:]==new[2:]:
                continue
            changes.setdefault(k,{})[label]={'from':old,'to':new}
    return dict(views=changes,stale=proposed['stale_dependencies'],
                unlinked_next=after[rev['pos']:rev['pos']+1],
                open_before=sorted(before['open_hooks']),open_after=sorted(proposed['open_hooks']))

def record(db,kind,target,k,note):
    require(note.strip(),'缺说明')
    return db.execute('insert into log(kind,target,k,note) values(?,?,?,?)',(kind,target,k,note)).lastrowid

def state(db, ids, term='', full=False):
    views={k:{} for k in KEYS}
    pending=[]; broken=[]; methods=[]; checked=set(); prefs={}; issues={}; seen=set()
    for e in db.execute('select * from log order by id'):
        k=e['kind']
        if k=='review':
            checked.add(e['target'])
        elif k=='prefer':
            prefs[e['k']]=e['note']
        elif k=='forget':
            prefs.pop(e['k'],None)
        elif k=='issue':
            issues[e['id']]=dict(e)
        elif k=='resolve':
            issues.pop(int(e['k']),None)
    for pos,rid in enumerate(ids,1):
        obj=get(db,rid,full)
        m=obj['meta']
        if rid not in checked:
            pending.append(pos)
        lost=set(m['refs'])-seen
        if lost:
            broken.append([pos,sorted(lost)])
            # A dependent revision cannot be evidence until its own sources are valid.
            continue
        seen.add(rid)
        for k in KEYS:
            for name,(v,quote) in m.get(k,{}).items():
                views[k][name]=[v,pos,rid,quote]
                if k=='method':
                    methods.append([pos,name,v])
    if term:
        views={k:{a:v for a,v in d.items() if term in a or term in v[0]} for k,d in views.items()}
    hooks={k:v for k,v in views.get('hook',{}).items() if not v[0].startswith(('回收','放弃'))}
    return dict(chapters=len(ids),pending=pending,stale_dependencies=broken,
                open_issues=list(issues.values()),preferences=prefs,open_hooks=hooks,
                recent_methods=methods[-5:],views={k:d for k,d in views.items() if d})

def at(ids,n):
    require(1<=n<=len(ids),'章号不存在')
    return ids[n-1]

def lineage(db,rid):
    """An inserted chapter keeps its identity as chapter numbers move."""
    while True:
        rev=get(db,rid,False)
        yield rid
        if rev['mode']!='replace':
            break
        rid=at(snapshot(db,rev['base'])[1],rev['pos'])

def execute(db,a):
    cmd=a.cmd
    base,ids=snapshot(db)
    if cmd=='impact':
        rev=get(db,a.rev)
        require(rev['base']==base,'该候选的原始快照已过期')
        return impact(db,ids,rev)
    if cmd=='stage':
        meta=json.loads(read(a.meta),object_pairs_hook=distinct) if a.meta else {}
        mode='replace' if a.replace is not None else ('insert' if a.before is not None else 'append')
        rid=stage(db,base,ids,a.title,read(a.file),meta,a.replace if a.replace is not None else a.before,mode,str(a.file))
        obj=get(db,rid)
        proposed=preview(ids,obj)
        return dict(candidate=rid,base=base,chapter=obj['pos'],mode=mode,
                    downstream=len(proposed)-obj['pos'],stale=state(db,proposed)['stale_dependencies'])
    if cmd=='accept':
        obj=get(db,a.rev)
        require(obj['base']==base,'进度已变化，候选过期。用 show --rev 取回后按最新进度重建候选')
        out=preview(ids,obj)
        return dict(snapshot=advance(db,base,out,'accept '+str(a.rev)),adopted=a.rev,chapter=obj['pos'],chapters=len(out))
    if cmd=='restore':
        _,out=snapshot(db,a.snapshot)
        for rid in out:
            get(db,rid)
        return dict(snapshot=advance(db,base,out,'restore '+str(a.snapshot)),previous=base,chapters=len(out))
    if cmd=='import':
        require(not ids,'请在空书库导入，旧库不覆盖')
        group=files(a.folder)
        for i,(n,f) in enumerate(group,1):
            require(n==i,'导入需从第1章起连续，缺章 '+str(i))
            ids.append(stage(db,base,ids,'',read(f),{},source=str(f)))
        return dict(snapshot=advance(db,base,ids,'import'),chapters=len(ids),warning='只导入正文，尚未提取事实或审读')
    if cmd=='show':
        return get(db, a.rev if a.rev is not None else at(ids,a.chapter))
    if cmd=='history':
        if a.log:
            return [dict(e) for e in db.execute('select * from log order by id desc limit ?', (a.limit,))]
        if a.versions:
            return [dict(e) for e in db.execute('select id,base,pos,mode,title,digest from rev order by id desc limit ?', (a.limit,))]
        return [dict(e) for e in db.execute('select id,parent,reason,created from snap order by id desc limit ?', (a.limit,))]
    if cmd=='find':
        require(a.term.strip(),'检索词为空')
        hits=[]
        for n,rid in reversed(list(enumerate(ids,1))):
            for i,line in enumerate(get(db,rid)['body'].splitlines(),1):
                p=line.find(a.term)
                if p<0: continue
                hits.append([n,rid,i,line[max(0,p-34):p+len(a.term)+48]])
                if len(hits)>=a.limit: return hits
        return hits
    if cmd=='retire':
        item=next((i for i in state(db,ids)['open_issues'] if i['id']==a.issue),None)
        require(item,'无此未结问题')
        require(not any(item['target'] in lineage(db,r) for r in ids),'相关章节仍在当前书中，请在对应版本上复检')
        require(a.note.strip(),'缺归档依据')
        return dict(log=record(db,'resolve',item['target'],str(a.issue),'旧分支归档 '+a.note.strip()))
    if cmd in ('review','issue','resolve'):
        rid=at(ids,a.chapter)
        require(rid==a.rev,'版本不匹配，请刷新状态后复核')
        if cmd=='resolve':
            item=next((i for i in state(db,ids)['open_issues'] if i['id']==a.issue),None)
            require(item,'无此未结问题')
            require(item['target'] in lineage(db,rid),'该问题不属于当前章的版本链')
        return dict(log=record(db,cmd,rid,str(a.issue if cmd=='resolve' else a.chapter),a.note))
    if cmd in ('prefer','forget'):
        return dict(log=record(db,cmd,0,a.key,a.note))
    if cmd in ('status','context','check'):
        result=state(db,ids,a.term,cmd=='check')
        if cmd=='context':
            stale={pos for pos,_ in result['stale_dependencies']}
            result['tail']=[dict(chapter=i,version=r,title=v['title'],needs_recheck=i in stale,
                                 summary='' if i in stale else v['meta'].get('summary',''),
                                 end='' if i in stale else v['body'][-a.chars:])
                            for i,r in list(enumerate(ids,1))[-a.last:] for v in [get(db,r)]]
            if not a.term:
                result['views']={k:dict(sorted(d.items(),key=lambda pair:-pair[1][1])[:6]) for k,d in result['views'].items()}
                result['open_hooks']=dict(list(result['open_hooks'].items())[:12])
            result['pending_count']=len(result['pending'])
            result['pending']=result['pending'][-8:]
            result['issue_count']=len(result['open_issues'])
            result['open_issues']=result['open_issues'][-8:]
        if cmd=='check':
            result['integrity']=db.execute('pragma integrity_check').fetchone()[0]
            require(result['integrity']=='ok','数据库完整性异常')
        return dict(snapshot=base,**result)
    if cmd=='export':
        require(ids,'当前没有已采用章节')
        s=state(db,ids)
        warn={k:len(s[k]) for k in ('pending','open_issues','stale_dependencies','open_hooks')}
        if a.final:
            require(not any(warn.values()),'仍有待核事项，未导出定稿 '+dumps(warn))
        rows=[(i,v['title'],v['body']) for i,r in enumerate(ids,1) for v in [get(db,r)]]
        save_new(a.out,render(rows,a.format))
        return dict(path=a.out,snapshot=base,chapters=len(rows),warnings=warn)

def positive(s):
    n=int(s)
    if n<1:
        raise argparse.ArgumentTypeError('需正整数')
    return n

def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('init')
    sub.add_parser('backup')
    a=sub.add_parser('stage')
    a.add_argument('file')
    a.add_argument('--title',default='')
    a.add_argument('--meta')
    m=a.add_mutually_exclusive_group()
    m.add_argument('--replace',type=positive)
    m.add_argument('--before',type=positive)
    sub.add_parser('accept').add_argument('rev',type=positive)
    sub.add_parser('impact').add_argument('rev',type=positive)
    sub.add_parser('restore').add_argument('snapshot',type=positive)
    sub.add_parser('import').add_argument('folder')
    a=sub.add_parser('show')
    m=a.add_mutually_exclusive_group(required=True)
    m.add_argument('--rev',type=positive)
    m.add_argument('--chapter',type=positive)
    for k in ('history','find'):
        a=sub.add_parser(k)
        a.add_argument('--limit',type=positive,default=15)
        if k=='find':
            a.add_argument('term')
        else:
            a.add_argument('--log',action='store_true')
            a.add_argument('--versions',action='store_true')
    for k in ('check','status','context'):
        a=sub.add_parser(k)
        a.add_argument('--term',default='')
        if k=='context':
            a.add_argument('--last',type=positive,default=2)
            a.add_argument('--chars',type=positive,default=300)
    for k in ('review','issue','resolve'):
        a=sub.add_parser(k)
        a.add_argument('chapter',type=positive)
        a.add_argument('rev',type=positive)
        if k=='resolve':
            a.add_argument('issue',type=positive)
        a.add_argument('note')
    for k in ('prefer','forget'):
        a=sub.add_parser(k)
        a.add_argument('key')
        a.add_argument('note')
    a=sub.add_parser('retire')
    a.add_argument('issue',type=positive)
    a.add_argument('note')
    a=sub.add_parser('export')
    a.add_argument('out')
    a.add_argument('--format',choices=['txt','md','json','csv'],default='txt')
    a.add_argument('--final',action='store_true')
    return p

def run(a):
    if a.cmd=='init':
        return init(a.root)
    f=a.root/DIRS[3]/DB
    require(f.is_file(),'书库不存在，请先 init')
    db=sqlite3.connect(f,timeout=5)
    db.row_factory=sqlite3.Row
    try:
        if a.cmd=='backup':
            dst=a.root/DIRS[4]/('book-'+uuid.uuid4().hex+'.sqlite3')
            dst.parent.mkdir(exist_ok=True)
            dest=sqlite3.connect(dst)
            try:
                db.backup(dest)
                require(dest.execute('pragma integrity_check').fetchone()[0]=='ok','备份未通过校验')
            finally:
                dest.close()
            return dict(backup=str(dst))
        with db:
            db.execute('begin' if a.cmd in ('status','context','check','show','find','history','export','impact') else 'begin immediate')
            return execute(db,a)
    finally:
        db.close()

def main():
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        print(dumps(run(parser().parse_args())))
    except (OSError,ValueError,sqlite3.Error,TypeError) as error:
        print(dumps({'error':str(error)}))
        return 1
    return 0

if __name__=='__main__':
    sys.exit(main())
