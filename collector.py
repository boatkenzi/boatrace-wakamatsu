"""若松公式サイト優先。未確認値は補完せず、時点と出典を保存する。芦屋の収集プログラムと同じ形で保存する。"""
import argparse, json, re, unicodedata, time, shutil
from datetime import datetime, timedelta, timezone
from itertools import permutations
from pathlib import Path
from urllib.parse import urlencode, urlparse, parse_qs
import ability, extras, form, scoring, scratch, stats, wakamatsu, wind

JST=timezone(timedelta(hours=9))
HOME='https://www.wmb.jp/sp/'
RANKING=HOME+'index.php?page=raceinfo-tokutenrank'
TIMERANK=HOME+'index.php?page=raceinfo-timerank'
NATIONAL='https://www.boatrace.jp/owpc/pc/race/'
LANES=set(str(i) for i in range(1,7))
COMBOS={'-'.join(x) for x in permutations('123456',3)}
EARLY=('entry','racer_stats','motor_rate','comments','motor_history','ability','meeting_results','reporter_prediction','course_last10','course_stats','score_rate','qualification_scenarios')
LATER=('meeting_st','exhibition_st','entry_order','exhibition_time','lap_time','turn_time','straight_time','tilt','parts','exhibition_weather','start_exhibition_evaluation','odds','result','payout','race_weather')
VENUE_EARLY=('leg_evaluation','boat_rate','recent_national','recent_local','motor_previous_evaluation','pre_inspection_time')  # 芦屋にはない項目と、大村に合わせて追加した項目
SCORE=('qualification_battle',)  # 公式の早見と得点率ランキングから計算する
WIND=('venue_wind_stats','wind_match')  # 風と波ごとの若松の傾向。wind_matchは展示の風と突き合わせた結果
FORM=('period_stats',)  # 期間ごとのコース別成績
VENUE_LATER=('scratched','weight','expert_prediction','exhibition_rating','latest_comments')
FREEZE={'comments','leg_evaluation'}
ALL=EARLY+LATER+extras.EXTRA+VENUE_EARLY+SCORE+WIND+FORM+VENUE_LATER
# 若松公式に欄がなく取れない項目。推測で埋めず、missingのまま理由を記録する
UNAVAILABLE={
 'motor_previous_evaluation':'若松公式のモーター履歴とモーター成績詳細に前節使用者と成績はある(motor_historyで収集)が、評価(グレード・短評)の欄がない(2027-01-02実測)',
 'exhibition_rating':'若松公式の直前情報表に展示評価列がない(展示タイム・一周・まわり足・直線のみ。2027-01-01収集分で確認)',
}
# レース前に出る項目だけを集めるモード。prefetchは前日の先取りで、朝の値で更新できる。
EARLY_PHASES=('prefetch','morning')
OK=('verified','derived','backup')

def now(): return datetime.now(JST).isoformat(timespec='seconds')

def clean(v): return unicodedata.normalize('NFKC',str(v or '')).strip()

def compact(v): return re.sub(r'\s+','',clean(v))

def number(v,low,high):
    s=compact(v).replace(',','')
    if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d+)?|\.\d+)',s): return None
    n=float(s)
    return n if low<=n<=high else None

def st(v):
    s=compact(v)
    if re.fullmatch(r'[FL]\.\d{2}',s): return s
    n=number(s,0,1)
    return n

def national_url(page, day, race): return NATIONAL+page+'?'+urlencode({'hd':day.replace('-',''),'jcd':'20','rno':race})

def cell(row,i): return row[i]['text']

def field(d,name,value,url,phase,detail=None,status='verified'):
    d[name]={'status':status,'value':value,'source':url,'collected_at':now(),'phase':phase}
    if detail: d[name]['detail']=detail

def failure(d, names, url, phase, exc):
    for n in names:
        if n not in d: field(d,n,None,url,phase,str(exc)[:250],'missing')

CLICK='''([kind,want])=>{
  const t=e=>e.textContent.normalize('NFKC').replace(/\\s+/g,''),all=[...document.querySelectorAll('ul')].map(u=>[...u.querySelectorAll('a')]);
  const ok={day:x=>x.length>1&&x.every(a=>/^(初日|最終日|\\d日目)$/.test(t(a))),race:x=>x.length>=10&&x.every(a=>/^\\d{1,2}R$/.test(t(a))),tab:x=>['出走表','直前情報','レース予想','結果'].every(w=>x.some(a=>t(a)===w&&(a.getAttribute('href')||'').startsWith('javascript')))}[kind];
  const a=(all.find(ok)||[]).find(a=>t(a)===want);if(!a)return false;a.click();return true}'''

def view(page, label, race, tab, parse, wait=14):
    """トップページの中で、日・レース・タブを選んで読む。表示が切り替わるまで読み直し、違う日やレースの値は受け取らない。"""
    last=ValueError('表示が切り替わらない')
    for attempt in range(2):
        if attempt or not page.url.startswith(HOME) or 'page=' in page.url:
            page.goto(HOME,wait_until='load',timeout=30000);time.sleep(1)
        try:
            for kind,want in (('day',label),('race',f'{race}R'),('tab',tab)):
                h=wakamatsu.heading(wakamatsu.soup(page.content())) if kind!='tab' else {}
                if (kind=='day' and h['day']==want) or (kind=='race' and h['race']==race): continue
                if not page.evaluate(CLICK,[kind,want]): raise ValueError(f'公式ページに「{want}」がない')
                time.sleep(1)
        except Exception as e: last=e;continue
        end=time.time()+wait
        while time.time()<end:
            s=wakamatsu.soup(page.content())
            try:
                h=wakamatsu.heading(s)
                if (h['race'],h['day'])!=(race,label): raise ValueError(f'表示中は{h["day"]} {h["race"]}R')
                return parse(s,h)
            except Exception as e: last=e
            time.sleep(1)
            if '更新待ち' in str(last) and time.time()>end-wait+4: raise last
    raise last

def complete(v): return all(x is not None for x in v.values())

def day_sources(page, day):
    """開催日程と得点率ランキング。日程は必ず要る。"""
    page.goto(HOME,wait_until='load',timeout=30000);time.sleep(1)
    days=wakamatsu.meeting_days(wakamatsu.soup(page.content()),datetime.now(JST).date())
    if day not in days: raise ValueError('若松公式の表示中の節に対象日がない')
    return {'days':days,'label':days[day]}

def ranking(page):
    page.goto(RANKING,wait_until='load',timeout=30000);return wakamatsu.ranking(wakamatsu.soup(page.content()))

def before_race(at, race, closed):
    """気象の時点「3R終了時点」「16:24現在」が、対象レースより前と言えるか"""
    m=re.search(r'(\d{1,2})R',at)
    if m: return int(m[1])<race
    t=re.search(r'(\d{1,2}):(\d{2})現在',at);e=re.fullmatch(r'(\d{1,2}):(\d{2})',closed)
    return '展示' in at or bool(t and e and (int(t[1]),int(t[2]))<(int(e[1]),int(e[2])))

def local_race(page, d, day, race, phase, src, daily, done, later=True):
    """出走表とレース予想のタブ。doneの項目は取り直さない。later のときは直前情報も読む。"""
    official=(src['program'] or {}).get(str(race));label=daily['label']
    def first(s,h):
        e=wakamatsu.roster(s)
        if official and any((official.get(k) or {}).get('registration')!=e[0][k]['registration'] for k in LANES): raise ValueError('公式番組表と出走表の登録番号が違う')
        wakamatsu.motor(s,e[0]);return s,h,e
    s,h,(entry,racers,marks)=view(page,label,race,'出走表',first)
    full=lambda v:'verified' if all(x is not None for x in v.values()) else 'partial'
    def put(name,make,url=HOME,**kw):
        if name in done: return
        try: v=make();field(d,name,v,url,phase,**{k:(x(v) if callable(x) else x) for k,x in kw.items()})
        except Exception as e: failure(d,[name],url,phase,e)
    put('entry',lambda:entry,detail='公式番組表と登録番号を照合済み' if official else '公式番組表との照合は未完了')
    put('racer_stats',lambda:racers,detail='平均STの空欄は、公式で .00 と出る(集計できる出走がない)選手',status=lambda v:'verified' if all(x[n] is not None for x in v.values() for n in x if n!='average_st') else 'partial')
    motors,boats,base,today,legs,jlc=wakamatsu.motor(s,entry)
    put('motor_rate',lambda:motors,status=lambda v:'verified' if all(complete(x) for x in v.values()) else 'partial')
    put('boat_rate',lambda:boats,status=lambda v:'verified' if all(complete(x) for x in v.values()) else 'partial')
    put('comments',lambda:base,detail='前日コメント',status=lambda v:'verified' if all(v.values()) else 'partial')
    if later:
        def latest():
            if not any(today.values()): raise ValueError('更新待ち: 当日コメント')
            return today
        put('latest_comments',latest,detail='当日コメント。ない艇は空欄。レース後に話した内容を含むことがある',status=lambda v:'verified' if all(v.values()) else 'partial')
    put('leg_evaluation',lambda:legs,detail='公式のモーター評価(出足・伸び足・回り足)',status=lambda v:'verified' if all(all(x.values()) for x in v.values()) else 'partial')
    put('pre_inspection_time',lambda:pre_inspection_value(daily.get('pre'),entry,motors,daily.get('pre_error','')),url=TIMERANK,detail='モーター抽選結果・前検タイムランキング。登録番号・選手名・モーター番号を出走表と照合',status=lambda v:'verified' if all(x['time'] is not None for x in v.values()) else 'partial')
    put('meeting_results',lambda:wakamatsu.meeting(s,entry,daily['days'],day,race),detail='対象レースより前の結果だけを保存')
    put('reporter_prediction',lambda:{**wakamatsu.prediction(s),'marks':marks,'jlc_marks':jlc},detail='前日の記者予想とJLCデータ予想。marks は印の順で1が本命')
    def course():
        v,span=wakamatsu.course_stats(s,entry);return v
    put('course_stats',course,detail='進入コース別の全国成績。率は着回数から計算',status='verified')
    put('recent_national',lambda:wakamatsu.recent(s,entry,False),detail='全国の過去3節')
    put('recent_local',lambda:wakamatsu.recent(s,entry,True),detail='若松の過去3節。出走がない選手は空')
    put('course_last10',lambda:wakamatsu.last10(s,entry),detail='枠番別。進入の空欄は枠なり',status=lambda v:'verified' if all(x['count']==10 for x in v.values()) else 'partial')
    try:
        rates,plans=wakamatsu.score(s,entry);note='公式の得点率早見。対象レースの直前までの得点で計算されている'
        field(d,'score_rate',rates,HOME,phase,detail=note,status='verified' if all(x['rate'] is not None for x in rates.values()) else 'partial')
        field(d,'qualification_scenarios',plans,HOME,phase,detail=note,status='verified' if all(y['rate'] is not None for x in plans.values() for y in x) else 'partial')
    except Exception as e: failure(d,['score_rate','qualification_scenarios'],HOME,phase,'予選ではない(公式の早見表示なし)' if '予選最終日までの表示' in wakamatsu.compact(s.get_text()) else e)
    def second(s,h): wakamatsu.motor_history(s,entry);return s
    try: q=view(page,label,race,'レース予想',second)
    except Exception as e: failure(d,[n for n in ('motor_history','ability') if n not in done]+(['expert_prediction'] if later else []),HOME,phase,e)
    else:
        put('motor_history',lambda:wakamatsu.motor_history(q,entry),detail='このモーターの前節から3節前まで。使われていない節は省く')
        def able():
            v=wakamatsu.ability_rows(q,entry)
            if all(x['lane_compatibility'] is None for x in v.values()): print(f'{race}R 能力指数のバーが読めない')
            return v
        put('ability',able,detail='若松公式の能力値・枠番相性・スタート力。値の空欄は公式で「－」の選手',status=lambda v:'verified' if all(x['lane_compatibility'] and x['start_power'] for x in v.values()) else 'partial')
        if later: put('expert_prediction',lambda:wakamatsu.expert(q),detail='日刊スポーツ記者の直前予想の買い目だけ(文章は転載できないため保存しない)。pit_hunter はピットハンター(ないレースは空)',status='verified')
    if not later: return entry
    times=('exhibition_time','lap_time','turn_time','straight_time','tilt')
    def third(s,h): wakamatsu.times(s,entry);return s,h
    try: x,h=view(page,label,race,'直前情報',third)
    except Exception as e: failure(d,list(times)+['parts','entry_order','exhibition_st','start_exhibition_evaluation','meeting_st','exhibition_weather'],HOME,phase,e);return entry
    flags='・'.join(w for w,on in (('安定板使用',h['stabilizer']),('周回短縮',h['short'])) if on);v=wakamatsu.times(x,entry)
    if not any(v['exhibition_time'].values()): failure(d,list(times),HOME,phase,'展示前')
    else:
        for n in times:
            if any(x is not None for x in v[n].values()): field(d,n,v[n],HOME,phase,detail=flags or None,status=full(v[n]))
            else: failure(d,[n],HOME,phase,'公式で計測値なし'+(f'({flags})' if flags else ''))
        field(d,'weight',{k:{'weight':v['weight'][k],'weight_adjustment':v['weight_adjustment'][k]} for k in LANES},HOME,phase,detail='体重と調整重量(kg)',status=full(v['weight']))
        put('parts',lambda:wakamatsu.parts(x,entry))
    try:
        order,starts,types,mst=wakamatsu.start_exhibition(x,entry);state='verified' if set(order)==LANES else 'partial'
        field(d,'meeting_st',mst,HOME,phase,detail='今節の平均STと平均スタート順',status=state)
        field(d,'entry_order',order,HOME,phase,status=state);field(d,'exhibition_st',starts,HOME,phase,status=state)
        field(d,'start_exhibition_evaluation',{'order':order,'st':starts,'start_type':types,'method':'official measured data only; no invented grade'},HOME,phase,status='derived' if state=='verified' else 'partial')
    except Exception as e: failure(d,['meeting_st','entry_order','exhibition_st','start_exhibition_evaluation'],HOME,phase,e)
    try:
        w,at=wakamatsu.weather(x);ok=before_race(at,race,h['closed_at'])
        field(d,'exhibition_weather',w,HOME,phase,detail=f'公式の直前情報の気象。{at}'+('' if ok else '。展示のときの値と確認できないため、風の傾向には使わない')+(f'。{flags}' if flags else ''),status='verified' if ok else 'partial')
    except Exception as e: failure(d,['exhibition_weather'],HOME,phase,e)
    return entry

def local_result(page, d, day, race, phase, entry, daily):
    def parse(s,h): return s,wakamatsu.result(s,entry)
    try: s,(r,pays,tech,starts)=view(page,daily['label'],race,'結果',parse,wait=6)
    except Exception as e: failure(d,['result','payout','race_weather'],HOME,phase,e);return
    field(d,'result',r,HOME,phase,detail='決まり手: '+(tech or '不明'),status='local_only');d['result'].update(technique=tech,st_by_course=starts)
    if pays: field(d,'payout',pays,HOME,phase,status='local_only')
    else: failure(d,['payout'],HOME,phase,'三連単の払戻がない')
    try: field(d,'race_weather',wakamatsu.weather(s)[0],HOME,phase)
    except Exception as e: failure(d,['race_weather'],HOME,phase,e)

def odds_rows(rows):
    if len(rows)!=20: raise ValueError('odds rows not 20')
    out={};second=[]
    for i,row in enumerate(rows):
        step=3 if i%4==0 else 2
        if len(row)!=step*6: raise ValueError('odds matrix shape')
        if step==3: second=[cell(row,j*step) for j in range(6)]
        for j in range(6):
            third=cell(row,j*step+step-2); raw=cell(row,j*step+step-1)
            k=f'{j+1}-{second[j]}-{third}'
            if k not in COMBOS or k in out: raise ValueError('odds combination mismatch')
            out[k]=number(raw,1,100000000)
    if set(out)!=COMBOS: raise ValueError('odds 120 combinations mismatch')
    return out

def national_odds(page,d,day,race,phase,entry,tries=3):
    # 表の描き替え中に読むと行数が欠けるため、間を置いて読み直す。
    for attempt in range(tries):
        try: return read_national_odds(page,d,day,race,phase,entry)
        except Exception:
            if attempt==tries-1: raise
            time.sleep(2*(attempt+1))

def read_national_odds(page,d,day,race,phase,entry):
    url=national_url('odds3t',day,race)
    page.goto(url,wait_until='domcontentloaded',timeout=30000)
    if parse_qs(urlparse(page.url).query)!={'hd':[day.replace('-','')],'jcd':['20'],'rno':[str(race)]}: raise ValueError('national odds date/race mismatch')
    page.locator('table').first.wait_for(state='attached',timeout=12000)
    candidates=page.locator('table').evaluate_all('''ts=>ts.map((t,i)=>({i,h:t.querySelector('thead')?.textContent.trim()||'',n:t.querySelectorAll('tbody tr').length}))''')
    matches=[x for x in candidates if x['n']==20 and all(compact(v['name']) in compact(x['h']) for v in entry.values())]
    if len(matches)!=1: raise ValueError('national odds roster/matrix not unique')
    rows=page.locator('table').nth(matches[0]['i']).evaluate('''t=>Array.from(t.querySelectorAll('tbody tr')).map(r=>Array.from(r.cells).map(c=>({text:c.textContent.trim().normalize('NFKC').replace(/\\s+/g,' ').trim()})))''')
    value=odds_rows(rows)
    closed=page.get_by_text('締切時オッズ',exact=True).count()>0
    field(d,'odds',{'type':'closing' if closed else 'snapshot','combinations':value},url,phase,detail='全国公式補助。取得時点を記録',status='verified' if all(v is not None for v in value.values()) else 'partial')

def national_tables(tables,entry):
    finish={}; payouts=[]
    for table in tables:
        heads=[compact(x) for x in table['headers']]
        for row in table['rows']:
            r=[compact(x) for x in row]
            if {'着','枠','ボートレーサー','レースタイム'}.issubset(heads) and len(r)>=4 and r[1] in LANES:
                k=r[1]; e=entry[k]; ident=e['registration']+compact(e['name'])
                if k in finish or r[2]!=ident or not r[0]: raise ValueError('national result identity mismatch')
                finish[k]={'finish':r[0],'name_time':compact(e['name'])+r[3]}
            if {'勝式','組番','払戻金'}.issubset(heads) and len(r)>=3 and r[0]=='3連単':
                combo=r[1]; amount=re.fullmatch(r'¥?([0-9,]+)円?',r[2])
                if combo not in COMBOS or amount is None: raise ValueError('national payout layout mismatch')
                payouts.append({'combination':combo,'yen':int(amount.group(1).replace(',',''))})
    return finish,payouts

def before_info(page,d,day,race,phase,entry):
    """全国公式の直前情報から、安定板の使用と新プロペラへの交換を読む。"""
    url=national_url('beforeinfo',day,race)
    page.goto(url,wait_until='domcontentloaded',timeout=30000)
    if parse_qs(urlparse(page.url).query)!={'hd':[day.replace('-','')],'jcd':['20'],'rno':[str(race)]}: raise ValueError('beforeinfo date/race mismatch')
    page.locator('a[href*="toban="]').first.wait_for(state='attached',timeout=12000)
    rows=page.locator('table tbody').evaluate_all('''bs=>bs.filter(b=>b.querySelector('a[href*="toban="]')).map(b=>({reg:(b.querySelector('a[href*="toban="]').href.match(/toban=(\\d{4})/)||[])[1],head:b.closest('table').querySelector('thead')?.textContent||'',cells:Array.from(b.querySelectorAll('td')).map(c=>c.textContent.trim())}))''')
    marks=propeller_marks(rows,entry)
    field(d,'stabilizer','安定板使用' in compact(page.locator('body').text_content()),url,phase,detail='全国公式の直前情報に「安定板使用」の表示があるか')
    # 展示タイム欄が空なら展示前。空欄を「交換なし」と決めつけない。
    if any(marks[k]['exhibition'] for k in LANES): field(d,'new_propeller',{k:v['mark']=='新' for k,v in marks.items()},url,phase)
    else: field(d,'new_propeller',None,url,phase,'展示前のため未確定','missing')

def propeller_marks(rows,entry):
    regs={e['registration']:k for k,e in entry.items()};out={}
    for r in rows:
        if r['reg'] in regs and 'プロペラ' in compact(r['head']) and len(r['cells'])>7:
            out[regs[r['reg']]]={'exhibition':clean(r['cells'][4]),'mark':clean(r['cells'][6])}
    if set(out)!=LANES or any(v['mark'] not in ('','新') for v in out.values()): raise ValueError('beforeinfo propeller layout mismatch')
    return out

def national_check(page,d,day,race,phase,entry):
    if not any(d.get(k,{}).get('value') for k in ('result','payout')): return
    url=national_url('raceresult',day,race)
    page.goto(url,wait_until='domcontentloaded',timeout=30000)
    if parse_qs(urlparse(page.url).query)!={'hd':[day.replace('-','')],'jcd':['20'],'rno':[str(race)]}: raise ValueError('national result date/race mismatch')
    tables=page.locator('table').evaluate_all('''ts=>ts.map(t=>({headers:Array.from(t.querySelectorAll('thead th')).map(x=>x.innerText.trim()),rows:Array.from(t.querySelectorAll('tbody tr')).map(r=>Array.from(r.cells).map(c=>c.innerText.trim()))}))''')
    finishes,payouts=national_tables(tables,entry)
    local=d.get('result',{}).get('value') or {}
    if set(finishes)==LANES and set(local)==LANES and all(compact(local[k]['finish'])==finishes[k]['finish'] and compact(local[k]['name_time'])==finishes[k]['name_time'] for k in LANES):
        d['result'].update(status='verified',crosscheck=url,crosschecked_at=now(),detail='全6艇の艇番・登録番号・氏名・着順・タイムを全国公式と照合')
    elif 'result' in d: d['result']['crosscheck_note']='全国公式の全着順照合未完了'
    localp=d.get('payout',{}).get('value') or []
    if payouts and sorted((p['combination'],p['yen']) for p in payouts)==sorted((p['combination'],p['yen']) for p in localp):
        d['payout'].update(status='verified',crosscheck=url,crosschecked_at=now(),detail='全国公式の三連単組番・払戻金と一致')
    elif 'payout' in d: d['payout']['crosscheck_note']='全国公式の三連単払戻照合未完了'

def merge(old,new,phase):
    for key,v in new.items():
        existing=old.get(key,{})
        # Never erase successfully collected values or morning snapshots with a later failure.
        # レース前に取れた値は、レース後の値で上書きしない。前日の先取りは当日朝の値でだけ更新できる。
        if key in FREEZE and existing.get('value') is not None and (existing.get('phase')=='morning' or (existing.get('phase')=='prefetch' and phase not in EARLY_PHASES)): continue
        if existing.get('status') in ('verified','derived') and v['status'] in ('missing','partial','local_only'): continue
        if phase=='morning' or v['status'] not in ('missing','partial') or existing.get('value') is None:
            old[key]=v
        elif existing.get('status')!='verified' and v.get('value') is not None: old[key]=v
    return old

def meeting_status(page, day):
    url=NATIONAL+'index?'+urlencode({'hd':day.replace('-','')})
    page.goto(url,wait_until='domcontentloaded',timeout=30000)
    expected=f'{int(day[5:7])}月{int(day[8:10])}日のレース情報'
    if not page.get_by_text(expected,exact=True).count(): return 'unknown'
    links=page.locator('a[href*="/race/racelist"]').evaluate_all('xs=>xs.map(x=>x.href)')
    dates=[parse_qs(urlparse(x).query) for x in links]
    venues={q['jcd'][0] for q in dates if q.get('hd')==[day.replace('-','')] and q.get('jcd')}
    return 'held' if '20' in venues else ('not_held' if venues else 'unknown')

def download(page, url):
    r=page.context.request.get(url,timeout=60000)
    if not r.ok: raise ValueError(f'HTTP {r.status}')
    return r.body()

def set_ability(f, index, phase):
    """若松公式で能力値が取れなかったときだけ、全国公式の期別成績で補う。"""
    entry=(f.get('entry') or {}).get('value')
    if not entry or (f.get('ability') or {}).get('value') or not index: return
    table,url,span=index;v={k:table.get(e['registration']) for k,e in entry.items()}
    field(f,'ability',v,url,phase,detail=f'若松公式で取れず、全国公式のレーサー期別成績で補完。算出期間 {span}',status='verified' if complete(v) else 'partial')

def set_battle(doc, race, snap, daily, phase):
    """勝負駆け。レースより前に集めた得点率だけを使い、レース後は計算しない。"""
    f=doc['races'][str(race)]['fields'];val=lambda x,n:(x['fields'].get(n) or {}).get('value')
    try:
        if not val(doc['races'][str(race)],'score_rate'): raise ValueError('予選ではない、または得点率早見がない')
        if not snap: raise ValueError('得点率ランキング未取得')
        got={int(n):x for n,x in doc['races'].items() if val(x,'entry')}
        if len(got)!=12: raise ValueError('当日の全レースの出走表がそろっていない')
        plans={n:val(x,'qualification_scenarios') for n,x in got.items() if val(x,'qualification_scenarios')}
        entries={n:{k:e['registration'] for k,e in val(x,'entry').items()} for n,x in got.items() if n in plans}
        rates={n:val(got[n],'score_rate') for n in plans};days=sorted(daily['days'])
        out=scoring.battle(race,entries,rates,plans,snap[0],days.index(doc['date'])==len(days)-3,phase in EARLY_PHASES)
    except Exception as e: failure(f,SCORE,RANKING,phase,e);return
    field(f,'qualification_battle',out,RANKING,phase,detail=f'公式の早見・得点表・得点率ランキング({snap[1]})から計算。18位を準優の線とみなす。線は他の選手の結果で動く',status='derived')

def set_scratched(f, phase):
    """欠場の艇を決め、展示はその艇を除いてそろっていれば確認済みにする。"""
    source=(f.get('odds') or {}).get('source') or HOME
    try: boats,why=scratch.find(f)
    except ValueError as e:
        if (f.get('scratched') or {}).get('value') is None: f.pop('scratched',None);failure(f,['scratched'],source,phase,e)
        return
    field(f,'scratched',boats,source,phase,detail=f'根拠: {why}。空なら欠場なし',status='derived')
    if not boats: return
    for n in ('exhibition_time','turn_time','straight_time','lap_time','tilt','entry_order','exhibition_st','start_exhibition_evaluation','meeting_st'):
        x=f.get(n) or {};v=x.get('value')
        if x.get('status')!='partial' or not v: continue
        if n=='start_exhibition_evaluation': v=v['order']
        have={k for k in v if not isinstance(v,dict) or v[k] is not None}
        if have>=LANES-set(boats): x['status']='derived' if n=='start_exhibition_evaluation' else 'verified';x['detail']=f'{"・".join(boats)}号艇は欠場'

def pre_inspection_value(pre, entry, motors, pre_error=''):
    """前検表を出走表に突き合わせる。登録番号・選手名・モーター番号が合わない値は使わない。"""
    if not pre: raise ValueError(pre_error or '前検タイム未取得')
    out={}
    for k,e in entry.items():
        v=pre.get(e['registration'])
        if not v: raise ValueError('対象選手が前検表にいない')
        if compact(v['name'])!=compact(e['name']): raise ValueError('前検表の選手名が出走表と違う')
        no=(motors.get(k) or {}).get('no')
        if no is not None and v['motor_no']!=no: raise ValueError('前検表のモーター番号が出走表と違う')
        out[k]=v
    return out

def set_unavailable(f, phase):
    """公式に欄がない項目を、missingのまま理由つきで記録する。値があるときは消さない。"""
    for name,why in UNAVAILABLE.items():
        if (f.get(name) or {}).get('value') is None:
            f.pop(name,None);failure(f,[name],HOME,phase,why)

def results_with_weather(day):
    """競走成績を1回だけ取り、風と波も一緒に保存する。"""
    text=stats.download('K',day)
    try: wind.add(text,day)
    except Exception as e: print('風と波の保存失敗:',day,str(e)[:100])
    return text

def set_wind(f, table, phase):
    if not table: failure(f,WIND,stats.OD2,phase,'風と波の記録がない');return
    field(f,'venue_wind_stats',table,stats.OD2,phase,detail='公式競走成績から自作集計。対象日より前の過去365日。風と波は各レースの公式記録',status='derived')
    w=f.get('exhibition_weather') or {}
    if w.get('status') not in OK or not w.get('value'): failure(f,['wind_match'],stats.OD2,phase,'展示のときの気象が未確定');return
    try: field(f,'wind_match',wind.match(table,w['value']),stats.OD2,phase,detail='展示時の風(レース中の風ではない)に合う過去の傾向。course1_range は1コース1着率の95%区間',status='derived')
    except (ValueError,KeyError) as e: failure(f,['wind_match'],stats.OD2,phase,e)

def tally(rec):
    rec['missing']=[k for k in ALL if rec['fields'].get(k,{}).get('status') not in OK]
    rec['missing_rate']=round(len(rec['missing'])/len(ALL),4)

def unfinished(doc, race):
    f=(doc['races'].get(str(race)) or {}).get('fields',{})
    return any((f.get(n) or {}).get('value') is None for n in ('result','payout'))

def main():
    p=argparse.ArgumentParser();p.add_argument('--date',default=datetime.now(JST).date().isoformat());p.add_argument('--phase',choices=['prefetch','morning','archive','night','live'],default='live');p.add_argument('--race',type=int,choices=range(1,13));p.add_argument('--unfinished',action='store_true',help='結果か払戻がないレースだけ');p.add_argument('--check-unfinished',action='store_true',help='結果がそろっていなければ終了コード1');a=p.parse_args()
    datetime.strptime(a.date,'%Y-%m-%d');path=Path('data')/(a.date+'.json');path.parent.mkdir(exist_ok=True)
    doc=json.loads(path.read_text()) if path.exists() else {'schema':1,'venue':'若松','venue_code':'20','date':a.date,'races':{}}
    if a.check_unfinished:
        raise SystemExit(1 if doc['races'] and any(unfinished(doc,r) for r in range(1,13)) else 0)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,**({'channel':'chrome'} if shutil.which('google-chrome') else {}));context=browser.new_context(viewport={'width':1400,'height':900},locale='ja-JP',timezone_id='Asia/Tokyo');page=context.new_page()
        try: status=meeting_status(page,a.date)
        except Exception: status='unknown'
        doc['meeting_status']=status
        if status=='not_held' and not doc['races']:
            doc['updated_at']=now();path.write_text(json.dumps(doc,ensure_ascii=False,indent=2));print('非開催日: 欠損率の対象外');browser.close();return
        daily=None
        try: daily=day_sources(page,a.date)
        except Exception as e:
            print('若松公式の日程:',str(e)[:160])
            if a.phase=='prefetch': browser.close();return
        # 追加項目の元データは1回だけ用意する。失敗しても本体の収集は続ける。
        history=[];venue=None;src={'program':None,'fixed':{},'open_api':None}
        try: history=stats.update(datetime.now(JST).date().isoformat(),fetch=results_with_weather);venue=stats.venue_stats(history,a.date)
        except Exception as e: print('統計更新失敗:',str(e)[:200])
        breeze=None
        try: breeze=wind.table(history,wind.load(),a.date)
        except Exception as e: print('風の傾向の計算失敗:',str(e)[:200])
        try: src=extras.load_sources(a.date)
        except Exception as e: print('追加データ取得失敗:',str(e)[:200])
        index=None
        try: index=ability.load(a.date,lambda u:download(page,u))
        except Exception as e: print('能力指数の取得失敗:',str(e)[:200])
        snap=None
        if a.phase in EARLY_PHASES+('live',) and daily:
            try: snap=ranking(page)
            except Exception as e: print('得点率ランキングの取得失敗:',str(e)[:120])
        if daily and a.phase!='night':
            try:
                page.goto(TIMERANK,wait_until='load',timeout=30000);time.sleep(1)
                daily['pre']=wakamatsu.pre_inspection(wakamatsu.soup(page.content()),a.date)
            except Exception as e: daily['pre_error']=str(e)[:200];print('前検タイムの取得失敗:',daily['pre_error'])
        races=[a.race] if a.race else list(range(1,13))
        if a.unfinished: races=[r for r in races if unfinished(doc,r)];print('取り直すレース:',races or 'なし')
        for race in races:
            rec=doc['races'].setdefault(str(race),{'fields':{},'attempts':[]});old=rec['fields'];new={};entry=old.get('entry',{}).get('value')
            if a.phase!='night':
                done=set() if a.phase in EARLY_PHASES else {n for n in EARLY+VENUE_EARLY if old.get(n,{}).get('status') in OK}
                later=a.phase not in EARLY_PHASES
                try:
                    if not daily: raise ValueError('若松公式の日程が読めない')
                    entry=local_race(page,new,a.date,race,a.phase,src,daily,done,later)
                except Exception as e: failure(new,[n for n in EARLY+VENUE_EARLY if n not in done],HOME,a.phase,e)
            if a.phase not in EARLY_PHASES and entry and daily: local_result(page,new,a.date,race,a.phase,entry,daily)
            if a.phase not in EARLY_PHASES and entry:
                try: national_odds(page,new,a.date,race,a.phase,entry)
                except Exception as e: failure(new,['odds'],national_url('odds3t',a.date,race),a.phase,e)
                try: before_info(page,new,a.date,race,a.phase,entry)
                except Exception as e: failure(new,['stabilizer','new_propeller'],national_url('beforeinfo',a.date,race),a.phase,e)
                try:
                    for k in ('result','payout'):
                        if k not in new and k in old: new[k]=old[k].copy()
                    national_check(page,new,a.date,race,a.phase,entry)
                except Exception as e: print(f'{race}R 結果の照合: {str(e)[:180]}')
            rec['fields']=merge(old,new,a.phase)
            # 締切前のオッズは、確定オッズで消えないよう別に残す。
            if (new.get('odds',{}).get('value') or {}).get('type')=='snapshot': rec['fields']['odds_before']=new['odds'].copy()
            try:
                if a.phase not in EARLY_PHASES and not (rec['fields'].get('scratched') or {}).get('value'):
                    filled=extras.backup_exhibition(rec['fields'],src,race,a.phase,field,st)
                    if filled: print(f'{race}R Open APIで補完:',', '.join(filled))
            except Exception as e: print(f'{race}R 展示の予備: {str(e)[:180]}')
            set_ability(rec['fields'],index,a.phase)
            set_wind(rec['fields'],breeze,a.phase);set_scratched(rec['fields'],a.phase);form.apply(rec['fields'],history,a.date,'20',a.phase,field,failure);set_unavailable(rec['fields'],a.phase)
            try: extras.apply(rec['fields'],race,a.phase,src,venue,history,a.date,field)
            except Exception as e: print(f'{race}R 追加項目: {str(e)[:180]}')
            rec['attempts'].append({'at':now(),'phase':a.phase,'statuses':{k:v['status'] for k,v in new.items()}})
            tally(rec)
            print(f'{race}R: {len(ALL)-len(rec["missing"])}/{len(ALL)} verified; missing/partial: {", ".join(rec["missing"])}',flush=True)
            doc['updated_at']=now();tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(doc,ensure_ascii=False,indent=2));tmp.replace(path)
        # 勝負駆けは、当日の全レースの出走表がそろってから計算する。
        for race in races:
            if a.phase in EARLY_PHASES+('live',): set_battle(doc,race,snap,daily,a.phase)
            elif not (doc['races'][str(race)]['fields'].get('qualification_battle') or {}).get('value'): failure(doc['races'][str(race)]['fields'],SCORE,RANKING,a.phase,'レース前に集めていないため計算しない')
            tally(doc['races'][str(race)])
        tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(doc,ensure_ascii=False,indent=2));tmp.replace(path)
        browser.close()
    print(path)

if __name__=='__main__': main()
