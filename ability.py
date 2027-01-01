"""全国公式のレーサー期別成績から、選手の能力指数を読む。

公式ファイル(fan + 算出期間の終わりの年月)は半年ごとに出る。能力指数だけを取り出し、
stats/ability/YYMM.csv (登録番号,級,前期能力指数,今期能力指数,算出期間の始まり,終わり) に残す。生年月日などは保存しない。
"""
import csv, tempfile
from pathlib import Path

ROOT=Path(__file__).parent/'stats'/'ability'
URL='https://www.boatrace.jp/static_extra/pc_static/download/data/kibetsu/fan{}.lzh'

def periods(day):
    """対象日に使える期を新しい順に2つ。芦屋・唐津の表示と同じく、1月1日と7月1日に切り替える。"""
    y,m=int(day[:4]),int(day[5:7]);out=[]
    y,half=(y,4) if m>=7 else (y-1,10)
    for _ in range(2):
        out.append(f'{y%100:02}{half:02}');y,half=(y,4) if half==10 else (y-1,10)
    return out

def parse(raw, period):
    """1人1行・固定長(バイト数は公式の「ファン手帳のレイアウト」による)。"""
    out=[];want=f'20{period[:2]}{period[2:]}'
    for line in raw.splitlines():
        if len(line)<187+8 or not line[:4].isdigit(): continue
        t=lambda a,b:line[a:b].decode('cp932','replace').strip()
        prev,cur,start,end=t(166,170),t(170,174),t(179,187),t(187,195)
        if not cur.isdigit() or not end.startswith(want): raise ValueError('期別成績の並びが想定と違う')
        out.append([t(0,4),t(39,41),int(prev)/100 if prev.isdigit() else '',int(cur)/100,start,end])
    if len(out)<1000: raise ValueError(f'期別成績の人数が少ない: {len(out)}')
    return out

def unpack(data):
    import lhafile
    with tempfile.NamedTemporaryFile(suffix='.lzh') as f:
        f.write(data);f.flush();a=lhafile.Lhafile(f.name);return a.read(a.infolist()[0].filename)

def load(day, get, root=ROOT):
    """-> ({登録番号: {index, previous_index}}, 出典, 算出期間)。保存済みの期は取りに行かない。"""
    for p in periods(day):
        path=Path(root)/f'{p}.csv'
        if not path.exists():
            try: rows=parse(unpack(get(URL.format(p))),p)
            except Exception as e: print('期別成績',p,str(e)[:120]);continue
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('w',encoding='utf-8',newline='') as f: csv.writer(f,lineterminator='\n').writerows(rows)
        with path.open(encoding='utf-8',newline='') as f: rows=list(csv.reader(f))
        return {r[0]:{'index':float(r[3]),'previous_index':float(r[2]) if r[2] else None} for r in rows},URL.format(p),f'{rows[0][4]}〜{rows[0][5]}'
    raise ValueError('期別成績を取得できない')
