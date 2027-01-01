"""若松の風・波ごとの傾向。公式競走成績のレース見出しにある風向・風速・波高から自作集計する。

stats/wakamatsu_weather.csv の1行 = 1レース: 日付,レース,天候,風向,風速(m),波高(cm)
向い風・追い風の区別は、若松公式の表示と、全国公式の水面図(北がほぼ下、左から右へ走る)による。
展示の気象に公式の表示が付いていれば毎回突き合わせ、違うときは使わない。
Open API の風向は矢印の向きで方角ではないため使わない。
"""
import csv, math, re
from collections import Counter
from pathlib import Path
import stats

PATH=Path(__file__).parent/'stats'/'wakamatsu_weather.csv'
RELATION={'北東':'追い風','東':'追い風','南東':'追い風','南西':'向い風','西':'向い風','北西':'向い風','北':'右横風','南':'左横風','無風':'無風'}
SPEED=((0,2,'0〜2m'),(3,4,'3〜4m'),(5,99,'5m以上'))
MIN=150  # これより少ない条件は偶然のぶれが大きいので、広い条件にまとめて見る
HEAD=re.compile(r'^\s+(\d{1,2})R\s.*?H\d{3,4}m\s+(\S+)\s+風\s+(\S+)\s+(\d+)m\s+波\s+(\d+)cm')

def parse(text, day, code='20'):
    m=re.search(code+'KBGN(.*?)'+code+'KEND',text,re.S);out=[]
    for line in (m.group(1).splitlines() if m else []):
        h=HEAD.match(line.replace('　',' '))
        if h and h[3] in RELATION: out.append([day,h[1],h[2],h[3],h[4],h[5]])
    return out

def load(path=PATH):
    if not Path(path).exists(): return []
    with Path(path).open(encoding='utf-8',newline='') as f: return list(csv.reader(f))

def add(text, day, path=PATH):
    """その日の分を入れ替える。取れた数が減るときは何もしない。"""
    new=parse(text,day);rows=load(path)
    if not new or len(new)<sum(r[0]==day for r in rows): return
    rows=sorted([r for r in rows if r[0]!=day]+new,key=lambda r:(r[0],int(r[1])))
    with Path(path).open('w',encoding='utf-8',newline='') as f: csv.writer(f,lineterminator='\n').writerows(rows)

def bucket(speed): return next(n for a,b,n in SPEED if a<=speed<=b)

def interval(w,n):
    """1着率の95%区間(ウィルソン法)。件数が少ないほど広くなる。"""
    p=w/n;z=1.96;c=p+z*z/(2*n);h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n));return [round(100*(c-h)/(1+z*z/n),1),round(100*(c+h)/(1+z*z/n),1)]

def summary(items):
    n=len(items);wins=Counter(w for w,_ in items);tech=Counter(t for _,t in items)
    return {'races':n,'win_rates':{str(c):stats.rate(wins[c],n) for c in range(1,7)},'course1_range':interval(wins[1],n) if n else None,'techniques':{t:stats.rate(tech[t],n) for t in stats.TECHS if tech[t]}}

def table(history, weather, target, code='20'):
    """対象日より前の過去365日だけで作る。"""
    w={(r[0],r[1]):r for r in weather};groups={}
    for r in stats.in_window(history,target):
        x=w.get((r[0],r[2])) if r[1]==code else None
        if not x: continue
        win=next((c for c in range(1,7) if r[3+c] and r[3+c].split(':')[1]=='1'),None)
        if win is None: continue
        rel,b,item=RELATION[x[3]],bucket(int(x[4])),(win,r[3])
        for key in ('全体','風向き:'+rel,'風速:'+b,'風向きと風速:'+rel+' '+b,'方角:'+x[3],'波高:'+('5cm以上' if int(x[5])>=5 else '4cm以下')): groups.setdefault(key,[]).append(item)
    return {k:summary(v) for k,v in sorted(groups.items())}

def read_exhibition(w):
    """展示の気象 -> (方角, 風速)"""
    d=re.match(r'(北東|北西|南東|南西|北|南|東|西|無風)',str(w.get('direction') or '').strip());s=re.match(r'(\d+)',str(w.get('wind') or '').strip())
    if not s or (not d and int(s[1])>0): raise ValueError('展示の風を読めない')
    return ('無風' if int(s[1])==0 else d[1]),int(s[1])

def match(t, w):
    """展示時の風に合う条件を選ぶ。件数が足りなければ風向きだけ、それでも足りなければ全体。"""
    d,s=read_exhibition(w);rel=RELATION[d]
    shown=re.search(r'\((.+?)\)',str(w.get('direction') or ''))
    if s and shown and re.sub(r'\s','',shown[1])!=rel: raise ValueError(f'公式の表示「{shown[1]}」と方角の対応が違う')
    base=t['全体']
    key=next((k for k in (f'風向きと風速:{rel} {bucket(s)}',f'風向き:{rel}') if t.get(k,{}).get('races',0)>=MIN),'全体')
    x=t[key];lo,hi=x['course1_range'];all1=base['win_rates']['1']
    verdict='全体と変わらない' if lo<=all1<=hi else ('1コースが普段より強い' if lo>all1 else '1コースが普段より弱い')
    return {'wind':f'{d} {s}m','relation':rel,'condition':key,**x,'course1_overall':all1,'course1_difference':round(x['win_rates']['1']-all1,1),'verdict':verdict}
