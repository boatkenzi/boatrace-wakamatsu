"""勝負駆け。若松公式の得点率早見と得点表、得点率ランキングから計算する。"""
import math
BORDER=18  # 準優勝戦3レース分。節によって変わることがある。

def standing(rate, plan):
    """公式の早見(1着〜6着になったときの得点率)から、今までの出走回数と得点を逆算する。"""
    a,b=plan[0],plan[5]
    if None in (a['rate'],b['rate'],a['points'],b['points']) or a['rate']<=b['rate']: raise ValueError('早見から出走回数を逆算できない')
    n=round((a['points']-b['points'])/(a['rate']-b['rate']))-1;total=round(a['rate']*(n+1)-a['points'])
    if n<0 or any(x['rate'] is None or abs((total+x['points'])/(n+1)-x['rate'])>.011 for x in plan) or (n and rate is not None and abs(total/n-rate)>.011): raise ValueError('早見と得点率が合わない')
    return n,total

def border_rate(points):
    r=sorted((x['rate'] for x in points.values() if x['rate'] is not None),reverse=True);return r[BORDER-1] if len(r)>=BORDER else None

def battle(race, entries, rates, plans, points, final, morning):
    """entries: {レース:{艇番:登録番号}} 当日全レース / rates・plans: {レース: 公式の早見} / points: ランキング"""
    line=border_rate(points);out={}
    if line is None: raise ValueError('18位の得点率がない')
    for k,reg in entries[race].items():
        if rates[race][k]['rate'] is None and all(x['rate'] is None for x in plans[race][k]): out[k]={'rate':None,'rank':None,'label':'対象外','condition':'公式に得点率がない(フライングなど)'};continue
        n,total=standing(rates[race][k]['rate'],plans[race][k])
        today=sorted(r for r,e in entries.items() if reg in e.values() and (morning or r>=race));m=len(today)
        tables=[[x['points'] for x in next(iter(plans[r].values()))] for r in today]
        need=max(0,math.ceil(round(line*(n+m)-total,6)))
        b={'rate':rates[race][k]['rate'],'rank':rates[race][k]['rank'],'races_left_today':today,'border_rate':line,'needed_points':need}
        if need<=sum(t[5] for t in tables): b.update(label='安全圏',condition='完走すれば届く')
        elif need>sum(t[0] for t in tables): b.update(label='届かない',condition='今日すべて1着でも届かない')
        elif m==1: b.update(label='勝負駆け',condition=('1着だけ' if (w:=max(i for i,p in enumerate(tables[0],1) if p>=need))==1 else f'{w}着以内'))
        else: b.update(label='勝負駆け',condition=f'今日の{m}走で合計{need}点')
        # 最終日より前は翌日以降で挽回できるため、勝負駆けと言い切らない
        if not final: b['label']={'安全圏':'今日は線の上を保てる','勝負駆け':'今日の着順しだいで線の上','届かない':'今日中は線に届かない'}[b['label']]
        out[k]=b
    return {'stage':'予選最終日(推定)' if final else '予選の途中(目安)','border':BORDER,'boats':out}
