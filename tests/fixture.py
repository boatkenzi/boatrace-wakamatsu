"""2026-12-30 若松4Rの公式ページの並びをまねた見本。値は公式表示から写した。"""
import json
P=[('B1','4487','三原 司','福 岡/福 岡/40'),('A2','4451','松崎 祐太郎','福 岡/宮 崎/39'),('A1','4932','新開 航','福 岡/福 岡/30'),('A2','4394','永嶋 裕一','福 岡/福 岡/40'),('B1','4336','松田 竜馬','福 岡/鹿児島/42'),('B2','5458','田中 大輝','福 岡/福 岡/20')]
PROF='https://www.boatrace.jp/owpc/pc/data/racersearch/profile?toban='
def prof(i): g,r,n,b=P[i];return f'<td><ul><li><span>{g}</span>{r}</li><li><a href="{PROF}{r}">{n}</a></li><li>{b}</li></ul></td>'
def name(i): return f'<td><div>{P[i][2]}</div></td>'
def td(*x): return ''.join(f'<td>{v}</td>' for v in x)
def th(*x): return ''.join(f'<th>{v}</th>' for v in x)
WHO='<p>級別/登録番号</p><p>選手名</p><p>支部/出身地/年齢</p>'
def top(race='4',day='４日目',title='予選',flags='',body=''):
    days='<div class="d"><div>12/</div>'+''.join(f'<dd><span>{n}</span><span>{w}</span></dd>' for n,w in zip((27,28,29,30,31),'日月火水木'))+'<div>1/</div><dd><span>1</span><span>金</span></dd></div>'
    tabs=''.join(f'<li><a href="javascript:void(0);">{x}</a></li>' for x in ('初　日','２日目','３日目','４日目','５日目','最終日'))
    races=''.join(f'<li><a href="javascript: void(0);"><span>{i}R</span></a></li>' for i in range(1,13))
    return f'<html><body><div><div>一般</div><div>{day}</div></div>{days}<ul><ul>{tabs}</ul></ul><ul>{races}</ul><div>{flags}<div><span>{race}R</span><span>{title}</span></div><dl><dt>締切時刻</dt><dd>締切</dd></dl></div>{body}</body></html>'
def rosters():
    r='';S=[('','.18','3.85','4.64','','16.4','27.2'),('','.16','6.18','6.10','10R','42.1','42.8'),('','.15','7.04','6.93','11R','46.7','46.3'),('','.15','6.13','5.52','9R','42.3','35.3'),('','.15','5.02','5.87','','29.5','40.0'),('F1','.00','1.65','1.13','8R','2.9','0.0')]
    for i,x in enumerate(S): r+=f'<tbody><tr><td><img src="/img/icon_{i+1}.png"></td><td>{i+1}</td>{prof(i)}{td(*x[:5])}</tr><tr>{td(*x[5:])}</tr></tbody>'
    f='<table><tr><th>進入</th></tr><tr><td>１ ２ ３ / ４ ５ ６</td></tr><tr><th>フォーカス</th></tr><tr><td><table><tr><th>３ = ４ &lt;</th><th>２ １</th></tr></table><table><tr><th>３ ー １ &lt;</th><th>４ ２</th></tr></table></td></tr><tr><th>コメント</th></tr><tr><td>新開がまくる。</td></tr></table>'
    return f'<table><thead><tr><th>記<br>者<br>印</th><th>枠</th><th>{WHO}</th>{th("F<br>L","平均<br>ST","全国","当地","早見")}</tr><tr><th>勝率<br>2連対率</th></tr></thead>{r}</table><h4>前日記者予想</h4>{f}'
def motors():
    M=[(47,70.5,32,32.5,'乗りにくさが出ていた。','○○△'),(10,50.0,33,30.4,'試運転は伸びる。','○◎○'),(45,29.4,59,30.2,'チルト０度の方がいい。','◎○○'),(17,39.1,71,42.3,'出足はすごくいい。','◎○◎'),(12,37.5,56,29.6,'ペラをたたく。','○○◎'),(50,30.0,13,38.9,'チルト３度は伸びる。','○◎○')];r=''
    for i,(n,a,b,c,t,e) in enumerate(M): r+=f'<tbody><tr><td></td><td>{i+1}</td>{prof(i)}<td><a href="https://info.wmb.jp/sp/motor.php?no={n}">{n}</a></td><td><a>{b}</a></td><td><div><span>前日</span><div>{t}</div><span>当日</span><div>当日{i+1}の感触。</div><table></table></div></td><td><table><tr><td>出足：{e[0]}</td></tr><tr><td>伸足：{e[1]}</td></tr><tr><td>回足：{e[2]}</td></tr></table></td></tr><tr>{td(a,c)}</tr></tbody>'
    j='<h4>JLCデータ予想</h4><table><tr><th>進入</th></tr><tr><td>１２３４５６</td></tr><tr><th>フォーカス</th><th>信頼度</th></tr><tr><td><ul><li>２ - ３ - ４</li><li>２ - ４ - ３</li></ul></td><td>80%</td></tr></table>'
    return f'<table><thead><tr><th>JLC印</th><th>枠</th><th>{WHO}</th>{th("モーター","ボート","選手コメント","モーター評価")}</tr><tr><th>No.<br>2連対率</th></tr></thead>{r}</table>{j}'
def meetings():
    r=''
    for i in range(6):
        runs={'R':['1','-','1','10','4','11','-','-','2','-','12','-'],'進':['2','-','6','3','1','2','-','-','1','-','1','-'],'ST':['.09','-','.14','.16','.07','F.01','-','-','.10','-','.10','-'],'S順':['2','-','4','5','3','1','-','-','1','-','1','-'],'着':['３','-','５','５','２','Ｆ','-','-','１','-','１','-']}
        for j,(k,v) in enumerate(runs.items()): r+='<tr>'+(f'<td>{i+1}</td>{name(i)}' if not j else '')+f'<td>{k}</td>{td(*v)}</tr>'
    return f'<table><thead><tr>{th("枠","選 手 名","")}{"".join(f"<th colspan=2>{x}</th>" for x in ("初日","２日目","３日目","４日目","５日目","最終日"))}</tr></thead>{r}</table>'
def courses():
    r=''
    for i in range(6):
        for c in range(1,7): r+='<tr>'+(f'<td>{i+1}</td>{name(i)}' if c==1 else '')+td(c,20 if c<6 else 0,'.15' if c<6 else '-',5 if c<6 else 0,4 if c<6 else 0,1 if c<6 else 0)+'</tr>'
    return f'<p>集計期間：2025年12月～2026年11月</p><table><tr>{th("枠","選 手 名","進入コース","進入回数","平均ST","1着回数","2着回数","3着回数")}</tr>{r}</table>'
def recents(local=False):
    r=''
    for i in range(6): r+=f'<tr><td>{i+1}</td>{name(i)}'+''.join(f'<td><div><span>一般</span>{"" if local else "<span>徳 山</span>"}</div><div>26/12/12～26/12/17</div></td>' if j<2 else '<td></td>' for j in range(3))+'</tr><tr>'+td('６５４','１転２','')+'</tr>'
    return f'<table><tr>{th("枠","選 手 名",("若松" if local else "")+"近況成績（グレード / 期間 / 成績）")}</tr><tr>{th("前節","2節前","3節前")}</tr>{r}</table>'
def tens():
    r=''
    for i in range(6): r+=f'<tbody><tr><td>{i+1}</td>{name(i)}{td(*(["" ]*8+["5",""]))}{td("5.90",".14","3.1")}</tr><tr>{td(*"１１３１６５１４５４")}</tr></tbody>'
    return f'<table><tr>{th("枠","選 手 名","コース/着順","枠番別データ")}</tr><tr>{th(*[f"{n} 走" for n in range(10,1,-1)],"前 走","勝率","平均 ST","スタート 順")}</tr>{r}</table>'
SCORE=[('3.80','35','4.83 4.50 4.17 3.83 3.50 3.33',''),('8.60','1','8.83 8.50 8.17 7.83 7.50 7.33','10R'),('8.60','1','8.83 8.50 8.17 7.83 7.50 7.33','11R'),('7.40','9','7.83 7.50 7.17 6.83 6.50 6.33','9R'),('7.40','9','7.83 7.50 7.17 6.83 6.50 6.33',''),('1.25','41','3.00 2.60 2.20 1.80 1.40 1.20','8R')]
def scores():
    r=''.join(f'<tr><td>{i+1}</td>{name(i)}{td(a,b,*c.split(),d)}</tr>' for i,(a,b,c,d) in enumerate(SCORE))
    return f'<table><tr>{th("枠","選 手 名","得点 率","順 位",*[f"{n}着" for n in range(1,7)],"早 見")}</tr>{r}</table><div>4R 得点表 <span>1着：10点</span><span>2着：8点</span><span>3着：6点</span><span>4着：4点</span><span>5着：2点</span><span>6着：1点</span></div>'
def entry_page(**k): return top(body=scores()+rosters()+motors()+meetings()+courses()+recents()+recents(True)+tens(),**k)
def forecast_page(**k):
    bar=lambda cls,n,on:''.join(f'<span class="{cls} blue_color {"colored" if j<on else "non-colored"}"></span>' for j in range(n))
    a=''.join(f'<tr><td>{i+1}</td>{prof(i)}<td>{v}</td><td>{bar("cpLevel",5,3)}</td><td>{bar("spLevel",8,5)}</td></tr>' for i,v in enumerate(('47','52','68','51','48','－')))
    h=''.join(f'<tbody><tr><td>{i+1}</td>{name(i)}<td><a>{40+i}</a><p>70.5</p></td>{td("前節","中澤 和志","１２４２")}</tr><tr>{td("2節前","北川 潤二","２２２４")}</tr><tr>{td("3節前","","")}</tr></tbody>' for i in range(6))
    x='<table><tr><th>直前予想</th></tr><tr><td><p>新開が俊敏に攻める</p><ul><li>３ = １ - ２ ４ ５</li><li>３ - ４ = １ ２ ５</li></ul><p>三原が先マイを決める。</p><p>提供：日刊スポーツ</p></td></tr></table><table><tr><th>かっぱくんのピットハンター</th></tr><tr><td><p>更新までお待ちください</p></td></tr></table>'
    return top(body=f'<table><tr><th>枠</th><th>{WHO}</th>{th("能力 値","枠番 相性","スタート 力")}</tr>{a}</table>{x}<table><tr>{th("枠","選 手 名","No","モーター履歴")}</tr><tr>{th("2連 対率","履歴","使用選手","節間成績")}</tr>{h}</table>',**k)
WEATHER='<table><tr>'+th('天候','風向','風速')+'</tr><tr>'+td('くもり','東<br>（追い風）','3m')+'</tr><tr>'+th('波高','気温','水温')+'</tr><tr>'+td('3cm','9.0℃','12.0℃')+'</tr></table>'
def exhibition_page(out=None,**k):
    t=''.join(f'<tr><td>{i+1}</td>{name(i)}{td("52.0","-0.5","" if i==out else "6.8"+str(i),"--.--","5.5"+str(i),"6.9"+str(i))}</tr><tr>{td("0.0")}</tr>' for i in range(6))
    p=''.join(f'<tr><td>{i+1}</td>{name(i)}<td>{"リング×1" if i==2 else ""}</td></tr>' for i in range(6))
    order=[i for i in (0,1,2,3,5,4) if i!=out];runs=zip('SSSDDD',('.25','.21','.39','F.05','.14','.22'))
    line=''.join(f'<div><img><span>{a}</span><span>{b}</span></div>' for a,b in list(runs)[:len(order)])
    s=''.join(f'<tr>{td(j+1,i+1)}{name(i)}{td(".15","3.1")}'+(f'<td rowspan=6>{line}</td>' if not j else '')+'</tr>' for j,i in enumerate(order))
    return top(body=f'<table><tr>{th("枠","選手名","体重/調整","チルト","展示 タイム","一周","まわり足","直線")}</tr>{t}</table><table><tr>{th("枠","選手名","部品交換")}</tr>{p}</table><table><tr>{th("コース","枠","選手名","今節 平均ST","スタート順","SD・スタート展示・ST")}</tr>{s}</table><div>水面気象状況：3R終了時点</div>{WEATHER}',**k)
def waiting_page(**k):
    t=''.join(f'<tr><td>{i+1}</td>{name(i)}{td("52.8","0.0","-.--")}{"<td rowspan=12>表示するデータが<br>ありません</td>" if not i else ""}</tr><tr><td></td></tr>' for i in range(6))
    return top(body=f'<table><tr>{th("枠","選手名","体重","チルト","展示 タイム","一周","まわり足","直線")}</tr><tr><th>調整</th></tr>{t}</table><p>更新までしばらくお待ちください。</p>',**k)
def result_page(**k):
    o=[(1,'１','1\'48"5'),(0,'２','1\'50"3'),(2,'３','1\'51"6'),(3,'４','1\'52"7'),(4,'５',''),(5,'Ｆ','')];r=''
    for j,(i,f,t) in enumerate(o): r+=f'<tr><td>{f}</td><td>{i+1}</td><td><div><a href="{PROF}{P[i][1]}">{P[i][2]}</a><div>{t}</div></div></td>'+('<td rowspan=6><div>.07</div><div>.08<p>差 し</p></div><div>.05</div><div>.02</div><div>.05</div><div>F.01</div></td>' if not j else '')+'</tr>'
    return top(body=f'<table><tr>{th("着","枠","選手名<br>タイム","")}</tr>{r}</table><table><tr>{th("","払い戻し","人気")}</tr><tr><th>3連単</th>{td("２ - １ - ３","1,760円","7")}</tr><tr><th>2連単</th>{td("２ - １","970円","6")}</tr></table>{WEATHER}',**k)
def timerank_page():
    # 芦屋公式の前検表(2027-01-02実測)と同じ並び。開催日程の帯つき
    days='<dl><dt>12</dt>'+''.join(f'<dd><span>{n}</span><span>{w}</span></dd>' for n,w in zip((27,28,29,30,31),'日月火水木'))+'<dt>1</dt><dd><span>1</span><span>金</span></dd></dl>'
    head='<tr><th rowspan="2">順位</th><th rowspan="2">登番 / 級別<br>選手名</th><th colspan="2">モーター</th><th colspan="2">ボート</th><th rowspan="2">前検<br>タイム</th></tr><tr><th>番号</th><th>2連対率</th><th>番号</th><th>2連対率</th></tr>'
    rows=''
    for i in range(24):
        g,r,n,b=P[i%6] if i<6 else ('B1',str(4000+i),'選手'+str(i),'福岡/福岡/30')
        rows+=f'<tr>{td(i+1,f"{r} / {g} {n}",(47,10,45,17,12,50)[i] if i<6 else 10+i,"40.0%",100+i,"30.0%","6.7"+str(i%10))}</tr>'
    return f'<html><body>{days}<table class="par-table01 group">{head}{rows}</table></body></html>'
