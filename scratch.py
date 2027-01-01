"""欠場の艇を見分ける。公式に欠場の一覧がないため、複数の手がかりがそろったときだけ判定する。"""

def find(f):
    """-> (欠場の艇番, 根拠)。レース前は「展示タイムが空」かつ「その艇がらみの3連単オッズだけが全部空」。結果が出たら着順の「欠」。"""
    val=lambda n:(f.get(n) or {}).get('value') or {}
    r=val('result')
    if len(r)==6: return sorted(k for k,v in r.items() if '欠' in str(v.get('finish'))),'結果の着順'
    times=val('exhibition_time');odds=val('odds_before') or val('odds')
    c=odds.get('combinations') or {}
    if len(times)!=6 or len(c)!=120: raise ValueError('展示前またはオッズ未取得のため未確定')
    blank={k for k,v in times.items() if v is None}
    if len(blank)==6: raise ValueError('展示前のため未確定')
    empty={k for k in '123456' if all(v is None for n,v in c.items() if k in n.split('-'))}
    if len(empty)==6: raise ValueError('オッズが空のため未確定')
    # 売られていない艇を除いた組がすべて売られていなければ、単なる取りこぼしと区別できない。
    if any(v is None for n,v in c.items() if not empty & set(n.split('-'))): raise ValueError('オッズが一部欠けているため未確定')
    if empty!=blank: raise ValueError(f'展示タイムとオッズの手がかりが合わない: 展示{sorted(blank)} オッズ{sorted(empty)}')
    return sorted(empty),'展示タイムと3連単オッズの有無'
