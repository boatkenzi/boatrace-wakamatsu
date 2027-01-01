"""期間ごとのコース別成績。全国24場の公式競走成績(stats/history)から自作する。対象日より前だけを使う。"""
import re
from collections import Counter
from datetime import date, timedelta
import stats

PERIODS=(('1か月',30),('3か月',91),('6か月',182),('1年',365))

def runs(rows, regs, target, days=365):
    """登録番号ごとの出走 -> [{day, venue, course, finish, st, st_rank, tech, inner_escape}]。欠場は数えない。"""
    start=(date.fromisoformat(target)-timedelta(days=days)).isoformat();out={g:[] for g in regs}
    for r in rows:
        if not start<=r[0]<target: continue
        b=[(c,*r[3+c].split(':')) for c in range(1,7) if r[3+c]]
        if not any(x[1] in out for x in b): continue
        sts=[float(x[3]) for x in b if re.fullmatch(r'0?\.\d+',x[3]) and x[2] not in 'FL'];first=next((x[1] for x in b if x[2]=='1' and x[0]==1),None)
        for c,g,f,s in b:
            if g not in out or f=='K': continue
            v=float(s) if re.fullmatch(r'0?\.\d+',s) and f not in 'FL' else None
            out[g].append({'day':r[0],'venue':r[1],'course':c,'finish':f,'st':v,'st_rank':1+sum(x<v for x in sts) if v is not None else None,'tech':r[3],'inner_escape':bool(first) and r[3]=='逃げ'})
    return out

def summary(x, course):
    """F・Lは出走数に入れず、別に数える。率の分母は starts。"""
    fl=sum(r['finish'] in 'FL' for r in x);x=[r for r in x if r['finish'] not in 'FL'];n=len(x);top=lambda s:stats.rate(sum(r['finish'] in s for r in x),n)
    mean=lambda k,d:(round(sum(v)/len(v),d) if (v:=[r[k] for r in x if r[k] is not None]) else None)
    o={'starts':n,'fl':fl,'win_rate':top('1'),'top2_rate':top('12'),'top3_rate':top('123'),'average_st':mean('st',3),'st_rank':mean('st_rank',2)}
    won=Counter(r['tech'] for r in x if r['finish']=='1')
    if course==1:
        lost=Counter(r['tech'] for r in x if r['finish']!='1')
        o.update(escape_rate=stats.rate(won['逃げ'],n),lost_to={k:stats.rate(lost[k],n) for k in ('差し','まくり','まくり差し') if lost[k]})
    else:
        o['won_by']={k:stats.rate(won[k],n) for k in stats.TECHS if won[k]}
        if course==2: o['let_inner_escape_rate']=stats.rate(sum(r['inner_escape'] for r in x),n)
    return o

def table(rows, entry, target, code, order=None):
    """order は展示の進入(1コースから順の艇番)。6艇そろわなければ枠なりとみなす。"""
    lanes=order if order and sorted(order)==list('123456') else list('123456');history=runs(rows,{e['registration'] for e in entry.values()},target);out={}
    for k,e in entry.items():
        c=lanes.index(k)+1;mine=[r for r in history[e['registration']] if r['course']==c]
        since=lambda d:(date.fromisoformat(target)-timedelta(days=d)).isoformat()
        out[k]={'course':c,**{n:summary([r for r in mine if r['day']>=since(d)],c) for n,d in PERIODS},'当地1年':summary([r for r in mine if r['venue']==code],c)}
    return out

def apply(f, rows, target, code, phase, field, failure):
    entry=(f.get('entry') or {}).get('value');o=f.get('entry_order') or {};order=o.get('value') if o.get('status') in ('verified','backup') else None
    f.pop('period_stats',None)
    if not entry or not rows: failure(f,['period_stats'],stats.OD2,phase,'出走表または競走成績が未取得');return
    how='展示の進入' if order and sorted(order)==list('123456') else '枠なりの進入'
    field(f,'period_stats',table(rows,entry,target,code,order),stats.OD2,phase,detail=f'公式競走成績から自作集計。{how}と同じコースでの成績。率の分母は starts(F・Lを除く)。starts が少ない期間は参考程度',status='derived')
