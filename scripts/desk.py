"""Observed text features and v3 command compatibility. No network or model."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
import re
import shutil
import sys
from pathlib import Path

from story import init, files, render, split_title, read, require, save_new, positive, dumps

LEGACY={'tomato':(2200,2800),'qimao':(2200,2800),'qidian':(3000,4500),'zongheng':(3000,4000),
        'jjwxc':(2500,4000),'feilu':(3000,5000),'douban':(3000,6000),'zhihu':(8000,15000),'generic':(2500,3500)}
ASK={
 'chapter':'局面在哪里因人物决定发生改变？代价是否带入下一场？',
 'prose':'下面的重复是人物节奏还是重复解释？删后是否还像这个人？',
 'opening':'第一场读者在等什么，首次兑现在哪？能否换到真正发生改变的那一刻开头？',
 'brief':'谁有自己的动机与阻力？哪些是待核市场假设？',
 'blurb':'标题承诺在简介里是否更具体？正文何时兑现？',
 'outline':'移除中段后结局是否照旧？谁在场外推动了转折？',
 'ledger':'未决项目是否有出处、最近动作、负责角色和回收方向？',
 'hitrate':'请用首场、中段代价与收尾验证立项，不预测市场命中率。'}
FIELDS={
 '当前字数':['words','字数','总字数'],'日均更新字数':['daily','日更','日均更新'],'断更天数':['gap_days','断更'],
 '10万字完读率':['wan_read','十万字完读率'],'万字完读率':[],'前10章完读率':['ch10_read','前十章完读率','前10章'],
 '7日追更率':['follow7','七日追更率'],'书架比':['shelf'],'在读人数':['readers','在读','当前在读'],
 '当月听读收益':['income','听读收益'],'作品评分':['score','评分'],'追更比':['追读比'],
 '完读率':[],'追更率':[],'收益':[],
 '7日追更人数':['七日追更人数'],'点击率':['CTR'],'曝光量':['曝光']}
def count(s):
    return len(re.sub(r'\s','',s))
def inputs(path):
    if path=='-':
        return [('-',sys.stdin.read())]
    p=Path(path)
    if p.is_dir():
        paths=sorted([x for x in p.iterdir() if x.is_file() and x.suffix.lower() in ('.md','.txt')],
                     key=lambda x:(int(re.search(r'\d+',x.stem)[0]) if re.search(r'\d+',x.stem) else 10**9,x.name))
        require(paths,'目录内没有 md/txt')
        return [(x.name,read(x)) for x in paths]
    return [(p.name,read(p))]

def inspect(t,kind='chapter',window=300,lo=None,hi=None,hero=''):
    require(t.strip(),'输入为空')
    lines=[(n,x.strip()) for n,x in enumerate(t.splitlines(),1) if x.strip()]
    repeats=defaultdict(list)
    starts=defaultdict(list)
    signals=[]
    for n,x in lines:
        if len(x)>=6:repeats[x].append(n)
        if len(x)>=8:starts[x[:4]].append(n)
        for m in re.finditer(r'不禁|下意识地|与此同时|毋庸置疑|此时此刻|感到|一股.{0,9}涌上|进行了|仿佛|[—]{2,}|[：:]|本章将|上[一章]+提到',x):
            signals.append([n,m.start()+1,m[0],x[max(0,m.start()-12):m.end()+12]])
    size=count(t)
    words=[len(x) for x in re.split(r'[。！？!?…\n]+',t) if x.strip()]
    nchar=sum(count(x) for x in re.findall(r'“([^”]*)”',t))
    result=dict(kind=kind,nonspace=size,han=len(re.findall(r'[\u3400-\u9fff]',t)),
                lines=len(lines),sentence_span=[min(words,default=0),max(words,default=0)],
                quoted_chars=nchar,quoted_share=round(nchar/size,4),signals=signals[:30],
                signals_total=len(signals),repeated_lines=[[k[:45],v] for k,v in repeats.items() if len(v)>1][:12],
                repeated_starts=[[k,v] for k,v in starts.items() if len(v)>2][:12],
                ending=lines[-1][1][-100:],editor_query=ASK[kind])
    if lo or hi:
        require(not (lo and hi and lo>hi),'下限大于上限')
        result['author_range']=[lo,hi]
        result['range_note']='偏短' if lo and size<lo else ('偏长' if hi and size>hi else '区间内')
    if hero:
        p=t.find(hero)
        result['literal_name_at']=p+1 if p>=0 else None
    if kind=='opening':
        result['front']=t[:window]
        result['windows']=['首行跟随谁','首场有何反常','首章得到什么','连读后还想知道什么']
    if kind in ('brief','blurb','outline','hitrate','ledger'):
        result['headings']=[x[:60] for _,x in lines if x.startswith('#')][:20]
        result['unfilled']=[n for n,x in lines if re.search(r'待填|待核|未回收|TODO|待定',x)][:30]
    return result

def metrics(s):
    alias={a:k for k,v in FIELDS.items() for a in [k]+v}
    values={};unknown=[]
    for line in s.splitlines():
        x=re.split(r'[:：]',line.strip().lstrip('-* '),maxsplit=1)
        if len(x)!=2:continue
        label=x[0].strip()
        unit=re.search(r'[(（](%|％|元|人|天|万字|字)[)）]$',label)
        k=alias.get(label[:unit.start()].strip() if unit else label)
        if k is None:
            unknown.append(x[0]);continue
        raw=x[1].strip()
        if raw in ('','缺','无','未知','-','待核'):continue
        if unit and re.fullmatch(r'\d+(?:\.\d+)?',raw):
            raw+=unit[1]
        require(k not in values,'字段重复 '+k)
        values[k]=raw
    return dict(values=values,missing=[k for k in FIELDS if k not in values],unmatched=unknown)
def compare(a,b):
    diff={}
    for k,v in a.items():
        if k not in b or k.endswith('比'):continue
        pat=r'(\d+(?:\.\d+)?)\s*(%|％|人|元|天|字|万字)?'
        x,y=re.fullmatch(pat,v),re.fullmatch(pat,b[k])
        if x and y and x[2]==y[2]:
            diff[k]=[round(float(x[1])-float(y[1]),5),('百分点' if x[2] in ('%','％') else x[2] or '原单位')]
    return diff
def plan(t,lo,hi):
    rows=[];notes=[];header=None
    for n,line in enumerate(t.splitlines(),1):
        if not line.strip().startswith('|'):continue
        cells=[x.strip() for x in line.strip().strip('|').split('|')]
        if cells[0] in ('章号','章节'):
            header=cells; continue
        if not header or re.fullmatch('[-: ]+',cells[0]):continue
        if len(cells)!=len(header):
            notes.append([n,'列数与表头不符']);continue
        row=dict(zip(header,cells))
        num=re.search(r'\d+',cells[0])
        require(num,'无法识别章号 '+cells[0])
        i=int(num[0])
        if rows and rows[-1][0]+1!=i:notes.append([n,'章号不连续或重复'])
        val=lambda k,k2:row.get(k) or row.get(k2,'')
        if not val('核心事件','事件'):notes.append([n,'缺核心事件'])
        w=val('字数目标','字数')
        if w.isdigit() and ((lo and int(w)<lo) or (hi and int(w)>hi)):notes.append([n,'目标字数超出作者范围'])
        rows.append((i,val('爽点类型','爽点'),val('章末钩子','钩子'),val('伏笔动作','伏笔')))
        for j,label in [(1,'回报'),(2,'收尾')]:
            if len(rows)>=3 and rows[-1][j] and len({x[j] for x in rows[-3:]})==1:
                notes.append([n,label+'连续三次相同，核实是否有意'])
    require(rows,'未找到章号表')
    sparse=[x[0] for x in rows if re.search(r'压制|受挫|隐忍|憋屈|危机',x[1])]
    gains=[x[0] for x in rows if re.search(r'逆转|反转|打脸|兑现|释放|破局|反击|和解|收获',x[1])]
    gaps=[[n,next((x for x in gains if x>n),None)] for n in sparse]
    return {'rows':len(rows),'observations':notes,'线索记录章':[x[0] for x in rows if x[3]],
            '回报分布':dict(Counter(x[1] for x in rows if x[1])),'已标转折章':gains,
            '压力与最近后续回报':gaps,'前三章回报与收尾':[list(x[:3]) for x in rows[:3]]}

def run(name):
    parser=argparse.ArgumentParser(description='本地文本观察，不判定作品质量、作者身份或流量。')
    arg=parser.add_argument
    arg('--json',action='store_true')
    arg('--out')
    if name in ('init_workspace','auto_backup','export'):
        arg('root',type=Path)
        if name=='auto_backup':arg('chapter')
        if name=='export':arg('--format',choices=['txt','md','csv','json'],default='txt')
    elif name=='chapter_ops':
        sel=parser.add_mutually_exclusive_group(required=True)
        sel.add_argument('--gen',type=positive)
        sel.add_argument('--check')
        arg('--low',type=positive)
        arg('--high',type=positive)
    elif name=='data_diagnosis':
        arg('--input',default='-')
        arg('--baseline')
    else:
        arg('path',nargs='?')
        arg('--all',dest='folder')
        arg('low',nargs='?',type=positive)
        arg('high',nargs='?',type=positive)
        arg('--platform',choices=list(LEGACY))
        arg('--window',type=positive,default=300)
        arg('--file')
        arg('--batch-dir')
        arg('--kind',choices=list(ASK),default={'opening_predict':'opening','zhuque_heuristic_check':'prose'}.get(name,'chapter'))
        arg('--min-words',type=positive)
        arg('--max-words',type=positive)
        arg('--protagonist',default='')
        arg('--ledger')
        arg('--chapter-index',type=int)
        arg('--self-test',action='store_true')
    a=parser.parse_args()
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    if name=='init_workspace':
        return init(a.root)
    if name=='auto_backup':
        require(re.fullmatch(r'(?:第)?\d+(?:章)?',a.chapter),'章号须是数字或第N章')
        n=int(re.search(r'\d+',a.chapter)[0])
        paths=[]
        for d in ('正文存稿','大纲细纲','设定文档'):
            for f in (a.root/d).glob('*'):
                if f.is_file() and (d=='设定文档' or re.match(rf'^第0*{n}章',f.name)):
                    paths.append(f)
        require(any(f.parent.name=='正文存稿' for f in paths),'没有该章的文件稿，数据库请用 story.py 的 backup')
        dest=a.root/'版本备份'/f'第{n}章_{stamp}'
        for f in paths:
            dst=dest/f.parent.name/f.name
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(f,dst)
            require(f.read_bytes()==dst.read_bytes(),'备份校验失败')
        return dict(backup=str(dest),files=[f.name for f in paths])
    if name=='export':
        rows=[(n,*split_title(read(p))) for n,p in files(a.root)]
        out=a.out or str(a.root.resolve().parent/('导出_'+stamp+'.'+a.format))
        save_new(out,render(rows,a.format))
        return dict(out=out,chapters=len(rows),numbers=[x[0] for x in rows])
    if name=='chapter_ops':
        if a.gen:
            result='| 章号 | 核心事件 | 爽点类型 | 章末钩子 | 伏笔动作 | 字数目标 |\n|---|---|---|---|---|---|\n'+''.join(
                f'| {i} | | | | | |\n' for i in range(1,a.gen+1))
        else:result=plan(read(a.check),a.low,a.high)
    elif name=='data_diagnosis':
        result=metrics(read(a.input) if a.input!='-' else sys.stdin.read())
        if a.baseline:
            prior=metrics(read(a.baseline))
            result['baseline']=prior
            result['delta']=compare(result['values'],prior['values'])
        result['next']='核对时间、样本、单位和渠道，比较最早出现变化的一段。缺值不按零，差值不能证明成因。'
    else:
        if a.self_test:
            require(inspect('甲乙。')['nonspace']==3,'计数异常')
            return dict(check='ok')
        path=a.batch_dir or a.file or a.folder or a.path
        require(path,'请传入文件、目录或 -')
        low,high=LEGACY.get(a.platform,(None,None))
        rows=inputs(path)
        if name=='opening_predict':
            front=[]
            for filename,body in rows:
                parts=[p for p in re.split(r'(?m)^[ \t]*分章[ \t]*\r?$|(?=^#{1,6}[ \t]+第\d+章)',body) if p.strip()]
                if len(parts)>1:
                    front.extend((f'{filename}#{i}',p.strip()) for i,p in enumerate(parts,1))
                else:
                    front.append((filename,body))
                if len(front)>=3: break
            rows=front[:3]
        result=dict(files={},notice='位置从 1 起，含标点，不计空白。栏目计数与平台规则无关。')
        for f,t in rows:
            data=inspect(t,a.kind,a.window,a.min_words or a.low or low,a.max_words or a.high or high,a.protagonist)
            if name=='check_chapter_wordcount':
                data={k:v for k,v in data.items() if k in ('nonspace','han','author_range','range_note')}
            result['files'][f]=data
        if a.ledger:result['ledger']=inspect(read(a.ledger),'ledger')
        if a.chapter_index is not None:result['chapter']=a.chapter_index
    if a.out:
        save_new(a.out,result if isinstance(result,str) else json.dumps(result,ensure_ascii=False,indent=2))
    return result

def main(name):
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        r=run(name)
        print(r if isinstance(r,str) else dumps(r))
        return 0
    except (ValueError,OSError) as e:
        print(dumps(dict(error=str(e))))
        return 1

if __name__=='__main__':
    sys.exit(main('viral_novel_audit'))
