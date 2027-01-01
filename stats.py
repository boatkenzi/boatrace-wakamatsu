"""公式の競走成績・番組表から作るオリジナル統計。対象日より前のレースだけを使い、結果の先読みをしない。

history/YYYY-MM.csv の1行 = 1レース: 日付,場,レース,決まり手,1コース〜6コース
各コースは「登録番号:着:ST」。着は1〜6、F/L/K/S は番号なしの記号で残す。
"""
import csv, re, tempfile, time, unicodedata, urllib.request
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT=Path(__file__).parent/'stats'/'history'
OD2='https://www1.mbrace.or.jp/od2/'
OPEN_API='https://raw.githubusercontent.com/BoatraceOpenAPI/api/gh-pages/docs/v1/'
TECHS=('逃げ','差し','まくり','まくり差し','抜き','恵まれ')
WINDOW=365
RESULT=re.compile(r'^  (\S\S|[FL] )  ([1-6]) (\d{4}) .{8}\s*\d+\s+\d+\s+[\d.]+\s+([1-6])\s+([FL]?\s?\d?\.\s?\d*)')

def nfkc(v): return unicodedata.normalize('NFKC',v).strip()

def parse_results(text, day):
    """競走成績テキスト -> 行のリスト"""
    rows=[]
    for code,body in re.findall(r'(\d\d)KBGN(.*?)\1KEND',text,re.S):
        race=None;tech=None;boats={}
        def flush():
            if race and tech in TECHS and boats: rows.append([day,code,str(race),tech]+[boats.get(c,'') for c in range(1,7)])
        for line in body.splitlines():
            head=re.match(r'^\s+(\d{1,2})R\s+.*H\d{3,4}m',line)
            if head: flush();race=int(head.group(1));tech=None;boats={};continue
            if 'ﾚｰｽﾀｲﾑ' in line: tech=nfkc(line.split('ﾚｰｽﾀｲﾑ')[1]);continue
            m=RESULT.match(line)
            if m and race:
                raw,_,reg,course,st=m.groups();raw=raw.strip()
                finish=str(int(raw)) if raw.isdigit() else raw[0]
                st=re.sub(r'\s','',st)
                boats[int(course)]=f'{reg}:{finish}:{st if re.search(r"[0-9]",st) else ""}'
        flush()
    return rows

def read_lzh(data):
    import lhafile
    with tempfile.NamedTemporaryFile(suffix='.lzh') as f:
        f.write(data);f.flush()
        a=lhafile.Lhafile(f.name);return a.read(a.infolist()[0].filename).decode('cp932','replace')

def download(kind, day):
    d=day.replace('-','');url=f'{OD2}{kind}/{d[:6]}/{kind.lower()}{d[2:]}.lzh'
    with urllib.request.urlopen(url,timeout=30) as r: return read_lzh(r.read())

def load(root=ROOT):
    rows=[]
    for p in sorted(Path(root).glob('*.csv')):
        with p.open(encoding='utf-8',newline='') as f: rows+=list(csv.reader(f))
    return rows

def save(rows, root=ROOT):
    root=Path(root);root.mkdir(parents=True,exist_ok=True);months={}
    for r in rows: months.setdefault(r[0][:7],[]).append(r)
    for m,x in months.items():
        x.sort(key=lambda r:(r[0],r[1],int(r[2])))
        with (root/f'{m}.csv').open('w',encoding='utf-8',newline='') as f: csv.writer(f,lineterminator='\n').writerows(x)

def update(today, root=ROOT, fetch=None, limit=10):
    """欠けている日と、途中だったかもしれない直近2日だけを取り直す。"""
    fetch=fetch or (lambda d: download('K',d))
    rows=load(root);have={r[0] for r in rows};t=date.fromisoformat(today)
    recent=[(t-timedelta(days=i)).isoformat() for i in range(2)]
    gaps=[d for d in ((t-timedelta(days=i)).isoformat() for i in range(2,30)) if d not in have]
    touched=[]
    for d in (recent+gaps)[:limit]:
        try: new=parse_results(fetch(d),d)
        except Exception as e: print('成績取得失敗',d,str(e)[:100]);continue
        if len(new)>=sum(r[0]==d for r in rows) and new:
            rows=[r for r in rows if r[0]!=d]+new;touched.append(d)
        time.sleep(1)
    if touched:
        months={d[:7] for d in touched};save([r for r in rows if r[0][:7] in months],root)
    return rows

def in_window(rows, target, days=WINDOW):
    start=(date.fromisoformat(target)-timedelta(days=days)).isoformat()
    return [r for r in rows if start<=r[0]<target]

def rate(n,d): return round(100*n/d,1) if d else None

def venue_stats(rows, target, code='20'):
    rows=[r for r in in_window(rows,target) if r[1]==code]
    out={}
    for c in range(1,7):
        f=[r[3+c].split(':')[1] for r in rows if r[3+c]];f=[x for x in f if x not in ('F','L','K')];n=len(f)
        wins=Counter(r[3] for r in rows if r[3+c] and r[3+c].split(':')[1]=='1');w=sum(wins.values())
        out[str(c)]={'starts':n,'win_rate':rate(f.count('1'),n),'top2_rate':rate(sum(x in '12' for x in f),n),'top3_rate':rate(sum(x in '123' for x in f),n),'wins':w,'winning_techniques':{t:wins[t] for t in TECHS if wins[t]}}
    return {'races':len(rows),'from':min((r[0] for r in rows),default=None),'to':max((r[0] for r in rows),default=None),'courses':out}

def racer_stats(rows, target, regs):
    regs=set(regs);out={g:{} for g in regs}
    for r in in_window(rows,target):
        for c in range(1,7):
            if not r[3+c]: continue
            reg,f,st=r[3+c].split(':')
            if reg not in regs or f=='K': continue
            x=out[reg].setdefault(str(c),{'starts':0,'win':0,'top2':0,'top3':0,'fl':0,'_st':[],'won_by':Counter(),'lost_to':Counter()})
            if f in ('F','L'): x['fl']+=1;continue
            x['starts']+=1;x['win']+=f=='1';x['top2']+=f in '12';x['top3']+=f in '123'
            if re.fullmatch(r'0?\.\d+',st): x['_st'].append(float(st))
            if f=='1': x['won_by'][r[3]]+=1
            elif c==1: x['lost_to'][r[3]]+=1
    for g in out:
        for x in out[g].values():
            s=x.pop('_st');n=x['starts'];x['average_st']=round(sum(s)/len(s),3) if s else None
            for k in ('win','top2','top3'): x[k+'_rate']=rate(x[k],n);del x[k]
            x['won_by']=dict(x['won_by']);x['lost_to']=dict(x['lost_to'])
        out[g]=dict(sorted(out[g].items()))
    return out

def backfill(today, days=WINDOW, root=ROOT):
    """最初の1回だけ使う。無い日だけを1日ずつ取り、途中経過も保存する。"""
    have={r[0] for r in load(root)};t=date.fromisoformat(today);new=[];fails=0
    def flush():
        if new: save(load(root)+new,root);new.clear()
    for i in range(1,days+1):
        d=(t-timedelta(days=i)).isoformat()
        if d in have: continue
        try: new+=parse_results(download('K',d),d);fails=0
        except Exception as e:
            print('成績取得失敗',d,str(e)[:100]);fails+=1
            if fails>=5: print('続けて失敗したため中止');break
        if i%20==0: flush();print(d,'まで完了',flush=True)
        time.sleep(1)
    flush()

if __name__=='__main__':
    import sys
    backfill(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else WINDOW)
