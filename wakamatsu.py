"""若松公式スマホサイトの読み取り。HTML文字列を受け取り、値だけを返す(通信はしない)。

1ページの中で日・レース・タブを切り替える作りなので、表の見出しと選手の登録番号で中身を確かめる。
並びが想定と違うときは例外にして、値を推測しない。
"""
import re, unicodedata
from datetime import date
from bs4 import BeautifulSoup

LANES=set('123456')
TECHS=('まくり差し','まくり','差し','逃げ','抜き','恵まれ')
def soup(html): return BeautifulSoup(html,'html.parser')
def nfkc(v): return unicodedata.normalize('NFKC',str(v or ''))
def clean(v): return re.sub(r'\s+',' ',nfkc(v)).strip()
def compact(v): return re.sub(r'\s+','',nfkc(v))
def text(n): return clean(n.get_text(' ',strip=True)) if n else ''
def tight(n): return compact(n.get_text()) if n else ''
def strings(n): return [clean(x) for x in n.stripped_strings]
def number(v,low,high):
    s=compact(v).replace(',','').rstrip('%')
    if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d+)?|\.\d+)',s): return None
    n=float(s);return n if low<=n<=high else None
def st(v):
    s=compact(v);m=re.fullmatch(r'([FL])0?\.?(\d{2})',s)
    return f'{m[1]}.{m[2]}' if m else number(s,0,1)
def cells(r): return r.find_all(['td','th'],recursive=False)
def rows_of(t): return [r for r in t.find_all('tr') if r.find_parent('table') is t]
def head(t): return ''.join(tight(r) for r in rows_of(t)[:2])
def find_table(s,*words,without=()):
    for t in s.find_all('table'):
        h=head(t)
        if all(w in h for w in words) and not any(w in h for w in without): return t
    raise ValueError(('更新待ち: ' if 'お待ちください' in s.get_text() else '')+'表が見つからない: '+'・'.join(words))
def need(d,what):
    if set(d)!=LANES: raise ValueError(what+': 6艇そろわない')
    return dict(sorted(d.items()))
def blocks(t, first):
    """1艇分ずつに分ける。first(セル列) が艇番を返した行から次の艇の前まで。"""
    out={};k=None
    for r in rows_of(t):
        c=cells(r);n=first(c)
        if n in LANES:
            if n in out: raise ValueError('同じ枠が2回出た')
            k=n;out[k]=[]
        if k and c: out[k].append(c)
    return need(out,'枠')
def lane0(c): return tight(c[0]) if len(c)>2 and c[0].name=='td' else None
def check(entry,k,node):
    if compact(node.get_text())!=compact(entry[k]['name']): raise ValueError('選手名が出走表と違う')

def meeting_days(s, today):
    """日程の帯「12/ 27 … 1/ 1」と日目の一覧 -> {日付: 日目の表示}。年は今日に近いほうを選ぶ"""
    labels=[]
    for a in s.find_all('a'):
        x=tight(a)
        if re.fullmatch(r'初日|最終日|\d日目',x) and x not in labels: labels.append(x)
    best=None
    for box in s.find_all(['div','dl','ul','p']):
        x=strings(box);y=''.join(re.sub(r'[日月火水木金土・祝()]','|',v) for v in x)
        if re.fullmatch(r'\d{1,2}/(?:\d{1,2}\|+|\d{1,2}/)+',y) and y.count('|')>=len(labels)>0 and (best is None or len(y)>=len(best)): best=y
    if not best: raise ValueError('開催日程の帯が読めない')
    out=[];month=None
    for m in re.finditer(r'(\d{1,2})(/|\|)',best):
        if m[2]=='/': month=int(m[1]);continue
        near=[]
        for y in (today.year-1,today.year,today.year+1):
            try: near.append(date(y,month,int(m[1])))
            except ValueError: pass
        out.append(min(near,key=lambda d:abs((d-today).days)))
    if len(out)!=len(labels) or out!=sorted(set(out)): raise ValueError('開催日数と日目の数が違う')
    return {d.isoformat():l for d,l in zip(out,labels)}

def heading(s):
    """「4R 一般戦 締切時刻 16:53」と表示中の日目 -> {race, title, closed_at, day, stabilizer, short}"""
    x=clean(s.get_text(' '));m=re.search(r'(?:^|\s)(\d{1,2})R\s+((?:(?!\d{1,2}R\s)[^\n]){1,24}?)\s+締切時刻\s+(\d{1,2}:\d{2}|締切|\S+)',x)
    if not m: raise ValueError('レースの見出しがない')
    d=next((tight(n) for n in s.find_all(['div','span','p','dd','li']) if not n.find(True) and not n.find_parent('a') and re.fullmatch(r'初日|最終日|\d日目',tight(n))),None)
    before=x[max(0,m.start()-40):m.start()+1]
    return {'race':int(m[1]),'title':compact(m[2]),'closed_at':m[3],'day':d,'stabilizer':'安定板使用' in before,'short':'周回短縮' in before}

PROFILE=re.compile(r'toban=(\d{4})')
def person(c):
    a=c.find('a',href=PROFILE);x=tight(c);g=re.match(r'([AB][12])',x);b=re.search(r'([^\d/]+)/([^\d/]+)/(\d{2})$',x)
    if not a or not g or not b: raise ValueError('選手欄')
    name=tight(a);branch=b[1][b[1].rfind(name)+len(name):] if name in b[1] else b[1]
    return {'registration':PROFILE.search(a['href'])[1],'name':name,'grade':g[1],'branch':branch,'birthplace':b[2],'age':int(b[3])}
def mark(c):
    """印の画像 icon_1.png 〜 -> 印の順(1が本命)。印なしは None"""
    i=c.find('img');m=re.search(r'icon_(\d)\.',(i.get('src') or '') if i else '');return int(m[1]) if m else None
def roster(s):
    t=find_table(s,'記者印','級別/登録番号','全国','当地','早見');entry={};racers={};marks={}
    for k,(a,b) in ((k,v[:2]) for k,v in blocks(t,lambda c:tight(c[1]) if len(c)==8 else None).items()):
        if len(a)!=8 or len(b)!=2: raise ValueError('選手成績の列数')
        entry[k]={**person(a[2]),'early_race':tight(a[7])}
        avg=st(a[4].get_text());v=lambda c,hi:number(c.get_text(),0,hi)
        # 平均ST .00 は出走が少ない選手の「値なし」
        racers[k]={'average_st':avg or None,'national_win':v(a[5],10),'national_2rate':v(b[0],100),'local_win':v(a[6],10),'local_2rate':v(b[1],100),'f_l':tight(a[3])}
        marks[k]=mark(a[0])
    if len({e['registration'] for e in entry.values()})!=6: raise ValueError('登録番号の重複')
    return entry,racers,marks
def motor(s, entry):
    """モーター・ボート・選手コメント・足の評価"""
    t=find_table(s,'モーター','ボート','選手コメント','モーター評価');motors={};boats={};base={};today={};legs={};marks={}
    for k,v in blocks(t,lambda c:tight(c[1]) if len(c)==7 else None).items():
        a,b=v[:2]
        if person(a[2])['registration']!=entry[k]['registration'] or len(b)!=2: raise ValueError('モーター欄の選手')
        motors[k]={'no':number(a[3].get_text(),1,999),'two_rate':number(b[0].get_text(),0,100)};boats[k]={'no':number(a[4].get_text(),1,999),'two_rate':number(b[1].get_text(),0,100)}
        x=strings(a[5]);part={'前日':[],'当日':[]};now=None
        for w in x:
            if w in part: now=w
            elif now: part[now].append(w)
        base[k]=' '.join(part['前日']);today[k]=' '.join(part['当日']);marks[k]=mark(a[0])
        legs[k]={n:(re.search(w+r':?([^\s出伸回:]{1,2})',tight(a[6])) or [None,''])[1] for n,w in (('出足','出足'),('伸び足','伸足'),('回り足','回足'))}
    return motors,boats,base,today,legs,marks
def meeting(s, entry, days, target, race):
    """節間成績。対象レース以後の結果は先読みになるので捨てる。"""
    t=find_table(s,'選手名','初日','2日目',without=('登録番号',));dates=sorted(days);out={}
    for k,v in blocks(t,lambda c:lane0(c) if len(c)>=5 and tight(c[2])=='R' else None).items():
        check(entry,k,v[0][1]);row={tight(v[0][2]):v[0][3:],**{tight(c[0]):c[1:] for c in v[1:]}}
        n=len(row['R'])
        if any(len(row.get(w,[]))!=n for w in ('進','ST','着')) or n!=2*len(dates): raise ValueError('節間成績の列数')
        runs=[]
        for i in range(n):
            r=number(row['R'][i].get_text(),1,12);f=tight(row['着'][i])
            if r is None or f in ('','-'): continue
            if (dates[i//2],int(r))>=(target,int(race)): continue
            c=tight(row['進'][i]);runs.append({'day':dates[i//2].replace('-',''),'race':int(r),'finish':f,'course':int(c) if c in LANES else None,'st':st(row['ST'][i].get_text()),'start_order':number(row['S順'][i].get_text(),1,6) if 'S順' in row else None})
        out[k]=runs
    return need(out,'節間成績')
def course_stats(s, entry):
    t=find_table(s,'進入','平均ST','1着回数');out={}
    for k,v in blocks(t,lambda c:lane0(c) if len(c)==8 else None).items():
        check(entry,k,v[0][1]);x=[]
        for c in v:
            c=c[-6:];n=number(c[1].get_text(),0,999);w=[number(q.get_text(),0,999) for q in c[3:]]
            if tight(c[0]) not in LANES or n is None or None in w: raise ValueError('コース別成績の並び')
            x.append({'course':tight(c[0]),'starts':int(n),'average_st':st(c[2].get_text()),'finish_counts':[int(q) for q in w],'finish_rates':[round(100*q/n,1) for q in w] if n else None})
        if [y['course'] for y in x]!=list('123456'): raise ValueError('コース別成績の進入順')
        out[k]=x
    m=re.search(r'集計期間:(\S+?月~\S+?月)',compact(s.get_text()));return out,(m[1] if m else '不明')
def recent(s, entry, local):
    t=find_table(s,'若松近況成績') if local else find_table(s,'近況成績','前節',without=('若松近況成績',));out={}
    for k,v in blocks(t,lambda c:lane0(c) if len(c)==5 else None).items():
        check(entry,k,v[0][1]);x=[]
        for a,b in zip(v[0][2:],v[1]):
            y=tight(a);m=re.match(r'(SG|PG1|G1|G2|G3|GI{1,3}|一般)(.*?)(\d\d/\d\d/\d\d~\d\d/\d\d/\d\d)$',y)
            if m: x.append({'grade':m[1],'venue':'若松' if local else m[2],'period':m[3],'results':tight(b)})
        out[k]=x
    return out
def last10(s, entry):
    t=find_table(s,'枠番別データ','コース/着順');out={}
    for k,v in blocks(t,lambda c:lane0(c) if len(c)==15 else None).items():
        a,b=v[:2];check(entry,k,a[1])
        if len(b)!=10: raise ValueError('過去10走の列数')
        runs=[]
        for i in range(10):
            c,f=tight(a[2+i]),tight(b[i])
            if f in ('','-'): continue
            runs.append({'runs_ago':10-i,'course':int(c) if c in LANES else (int(k) if not c else None),'finish':f})
        out[k]={'runs':runs,'count':len(runs),'win_rate':number(a[12].get_text(),0,10),'average_st':st(a[13].get_text()),'start_order':number(a[14].get_text(),1,6)}
    return out
def score(s, entry):
    """公式の得点率早見と、そのレースの得点表"""
    t=find_table(s,'得点率','順位','1着','6着');rates={};plans={};pts={int(a):int(b) for a,b in re.findall(r'([1-6])着:(\d+)点',compact(s.get_text()))}
    for r in rows_of(t):
        c=cells(r);k=lane0(c)
        if k not in LANES: continue
        if len(c)!=11: raise ValueError('得点率早見の列数')
        check(entry,k,c[1]);rates[k]={'rate':number(c[2].get_text(),-20,20),'rank':number(c[3].get_text(),1,99),'early_race':tight(c[10])}
        plans[k]=[{'finish':i,'points':pts.get(i),'rate':number(c[3+i].get_text(),-20,20)} for i in range(1,7)]
    return need(rates,'得点率'),plans
def labelled(t):
    """「見出しの行→中身の行」と続く表を辞書にする。"""
    out={};rows=rows_of(t);i=0
    while i+1<len(rows):
        h=[tight(c) for c in cells(rows[i])];v=cells(rows[i+1])
        for a,b in zip(h,v): out.setdefault(a,b)
        i+=2
    return out
def focus(n):
    """買い目の並び。全角のつなぎ棒は半角にそろえる。"""
    lis=n.find_all('table') or n.find_all('li');x=[re.sub(r'[ー―−–—]','-',tight(y)) for y in lis];return [y for y in x if re.match(r'[1-6][-=]',y)]
def prediction(s):
    """出走表の面にある前日記者予想とJLCデータ予想"""
    out={}
    for key,word in (('reporter','前日記者予想'),('jlc_data','JLCデータ予想')):
        h=next((x for x in s.find_all(['h2','h3','h4']) if tight(x)==word),None);t=h.find_next('table') if h else None
        if t is None: continue
        d=labelled(t);conf=d.get('信頼度')
        out[key]={'entry':tight(d.get('進入')),'focus':focus(d['フォーカス']) if d.get('フォーカス') else [],'confidence':number(conf.get_text(),0,100) if conf else None}
    if not any(v['focus'] for v in out.values()): raise ValueError('予想がない')
    return out
def motor_history(s, entry):
    t=find_table(s,'モーター履歴','使用選手');out={}
    for k,v in blocks(t,lambda c:lane0(c) if len(c)==6 else None).items():
        check(entry,k,v[0][1]);no=strings(v[0][2])
        out[k]=[{'motor_no':int(no[0]),'meeting':tight(c[0]),'racer':tight(c[1]),'results':tight(c[2])} for c in (r[-3:] for r in v) if tight(c[1])]
    return out
def ability_rows(s, entry):
    """能力値と、枠番相性・スタート力のバー。バーは塗られた数だけを数える。"""
    t=find_table(s,'能力値','枠番相性','スタート力');out={}
    for r in rows_of(t):
        c=cells(r);k=lane0(c)
        if k not in LANES: continue
        if person(c[1])['registration']!=entry[k]['registration']: raise ValueError('能力指数の選手')
        bars={}
        for name,cls,n in (('lane_compatibility','cpLevel',5),('start_power','spLevel',8)):
            x=[set(e.get('class') or []) for e in r.find_all(True) if cls in (e.get('class') or [])]
            good=len(x)==n and all(('colored' in y)!=('non-colored' in y) for y in x)
            bars[name]={'filled':sum('colored' in y for y in x),'max':n} if good else None
        out[k]={'index':number(c[2].get_text(),0,100),**bars}
    return need(out,'能力指数')
def expert(s):
    """オリジナル直前予想(日刊スポーツ記者)とピットハンター。転載できないので文章は返さず、買い目だけにする。"""
    def box(word):
        t=next((t for t in s.find_all('table') if head(t).startswith(word)),None)
        if t is None: return None
        ps=[text(p) for p in t.find_all('p') if text(p) and '提供' not in text(p)]
        if any('お待ちください' in p for p in ps): return None
        f=focus(t);return {'focus':f} if f else None
    a,b=box('直前予想'),box('かっぱくんのピットハンター')
    if not a and not b: raise ValueError('更新待ち: 直前予想')
    return {'focus':a['focus'] if a else [],'pit_hunter':b}
def ranking(s):
    """得点率ランキング -> {登録番号: {rate, rank, total, starts}}, 集計時点の表示"""
    t=find_table(s,'得点率','減点','出走回数');out={}
    for r in rows_of(t):
        c=cells(r);a=c[1].find('a',href=PROFILE) if len(c)==6 else None
        if a: out[PROFILE.search(a['href'])[1]]={'rate':number(c[2].get_text(),-20,20),'rank':number(c[0].get_text(),1,99),'total':number(c[3].get_text(),-200,300),'starts':number(c[5].get_text(),0,20)}
    if len(out)<18: raise ValueError('得点率ランキングが読めない')
    m=re.search(r'(\S{1,20}時点)の?データを表示',compact(s.get_text()));return out,(m[1] if m else '時点不明')

def times(s, entry):
    t=find_table(s,'チルト','展示タイム','まわり足','直線');names=('weight','tilt','exhibition_time','lap_time','turn_time','straight_time');out={n:{} for n in names+('weight_adjustment',)}
    # 計測値がないときは右の3列が「表示するデータがありません」の1マスにまとまる
    for k,v in blocks(t,lambda c:lane0(c) if 5<=len(c)<=8 else None).items():
        check(entry,k,v[0][1]);c=v[0][2:]
        for i,(n,lo,hi) in enumerate(zip(names,(30,-2,5,20,3,3),(99,4,9,60,15,15))): out[n][k]=number(c[i].get_text(),lo,hi) if i<len(c) else None
        out['weight_adjustment'][k]=(number(v[1][0].get_text(),0,20) or 0.0) if len(v)>1 and v[1] else None
    return out
def parts(s, entry):
    t=find_table(s,'枠','選手名','部品交換');out={}
    for r in rows_of(t):
        c=cells(r)
        if len(c)==3 and tight(c[0]) in LANES: check(entry,tight(c[0]),c[1]);out[tight(c[0])]=text(c[2]) or '公式欄空白'
    return need(out,'部品交換')
def start_exhibition(s, entry):
    """上から進入順。展示STは1つのセルに「S .25 S .21 …」と進入順で入っている。"""
    t=find_table(s,'今節平均ST','スタート順','スタート展示');order=[];mst={};line=None
    for r in rows_of(t):
        c=cells(r)
        if len(c)<5 or c[1].name!='td' or tight(c[1]) not in LANES: continue
        k=tight(c[1]);check(entry,k,c[2]);order.append(k);mst[k]={'average_st':st(c[3].get_text()),'start_order':number(c[4].get_text(),1,6)}
        if len(c)>5 and line is None: line=' '.join(w for x in c[5:] for w in strings(x))
    pairs=re.findall(r'([SD])\s*([FL]?\s*0?\.\d{2}|[FL])',line or '')
    starts={k:st(p[1]) for k,p in zip(order,pairs)} if len(pairs)==len(order) else {}
    if not order or len(set(order))!=len(order): raise ValueError('スタート展示の進入')
    if len(starts)!=len(order) or any(v is None for v in starts.values()): raise ValueError('展示STが進入とそろわない')
    return order,starts,{k:p[0] for k,p in zip(order,pairs)},mst
def weather(s):
    t=find_table(s,'天候','風向','風速');d=labelled(t);v={k:text(d.get(w)) for k,w in (('weather','天候'),('direction','風向'),('wind','風速'),('wave','波高'),('air_temp','気温'),('water_temp','水温'))}
    if any(x in ('','-','--') for x in v.values()): raise ValueError('気象がない')
    v['direction']=compact(v['direction']);m=re.search(r'水面気象状況:?(\S{1,12}?(?:時点|現在))',compact(s.get_text()));label=m[1] if m else '時点不明'
    return v,label
def result(s, entry):
    t=find_table(s,'着','枠','選手名タイム');out={};tech='';starts=[]
    for r in rows_of(t):
        c=cells(r)
        if len(c)<3 or tight(c[1]) not in LANES or c[0].name!='td': continue
        k=tight(c[1]);a=c[2].find('a',href=PROFILE)
        if not a or PROFILE.search(a['href'])[1]!=entry[k]['registration']: raise ValueError('結果の選手が出走表と違う')
        m=re.search(r"\d'\d\d\"\d",nfkc(c[2].get_text()));out[k]={'finish':tight(c[0]),'name_time':tight(a)+(m[0] if m else '')}
        if len(c)>3:
            x=tight(c[3]);tech=next((w for w in TECHS if w in x),'');starts=re.findall(r'[FL]?\.\d{2}|[FL](?!\.)',re.sub('|'.join(TECHS),' ',x))
    pays=[];on=False;t=find_table(s,'払い戻し','人気')
    for r in rows_of(t):
        c=cells(r)
        if c and c[0].name=='th': on=tight(c[0])=='3連単';c=c[1:]
        if on and len(c)>=2:
            combo=re.sub(r'[ー―−–]','-',tight(c[0]));yen=re.fullmatch(r'([\d,]+)円',tight(c[1]))
            if re.fullmatch(r'[1-6]-[1-6]-[1-6]',combo) and yen: pays.append({'combination':combo,'yen':int(yen[1].replace(',',''))})
    return need(out,'結果'),pays,tech,starts
def pre_inspection(s, day):
    """モーター抽選結果・前検タイムランキング -> {登録番号: 値}。

    節の合間は表自体が表示されない(2027-01-02実測: 「次節開催までしばらくお待ちください」)。
    開催日程の帯が読めるときは、対象日が期間内にあることも確かめる。
    """
    pairs=[];month=None
    for e in s.find_all(['dt','dd']):
        x=tight(e);h=re.fullmatch(r'(\d{1,2})/?',x) if e.name=='dt' else None
        v=re.match(r'(\d{1,2})[日月火水木金土祝]',x) if e.name=='dd' else None
        if h: month=int(h[1])
        elif v and month: pairs.append((month,int(v[1])))
        elif pairs: break
    if pairs and (int(day[5:7]),int(day[8:10])) not in pairs: raise ValueError('前検タイムの開催期間に対象日がない')
    t=next((t for t in s.find_all('table') if '前検' in head(t) and '順位' in head(t)),None)
    if t is None: raise ValueError('前検タイム表がない(節の合間は表示されない)')
    out={}
    for r in rows_of(t):
        c=cells(r)
        if len(c)!=7: continue
        m=re.match(r'(\d{4})\s*/\s*([AB][12])\s+(.+)',text(c[1]))
        if not m: continue
        out[m[1]]={'rank':number(c[0].get_text(),1,100),'name':clean(m[3]),'motor_no':number(c[2].get_text(),1,999),'motor_2rate':number(c[3].get_text(),0,100),'boat_no':number(c[4].get_text(),1,999),'boat_2rate':number(c[5].get_text(),0,100),'time':number(c[6].get_text(),5,9)}
    if len(out)<18: raise ValueError('前検タイムが読めない')
    return out
