import os, sys, unittest
from datetime import date
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..'));sys.path.insert(0,os.path.dirname(__file__))
import collector as C, extras, fixture as F, scoring, scratch, wakamatsu as W, wind

class Read(unittest.TestCase):
    def setUp(self): self.s=W.soup(F.entry_page());self.e,self.r,self.m=W.roster(self.s);self.days=W.meeting_days(self.s,date(2027,1,1))
    def test_days_over_new_year(self):
        for now in (date(2027,1,1),date(2026,12,27)):
            d=W.meeting_days(self.s,now);self.assertEqual(list(d),['2026-12-27','2026-12-28','2026-12-29','2026-12-30','2026-12-31','2027-01-01']);self.assertEqual(d['2026-12-30'],'4日目');self.assertEqual(d['2027-01-01'],'最終日')
    def test_heading(self):
        h=W.heading(self.s);self.assertEqual((h['race'],h['day'],h['title'],h['stabilizer']),(4,'4日目','予選',False))
        h=W.heading(W.soup(F.top(race='10',day='最終日',title='一般戦',flags='<span>安定板使用</span><span>周回短縮</span>')));self.assertEqual((h['race'],h['day'],h['title'],h['stabilizer'],h['short']),(10,'最終日','一般戦',True,True))
    def test_roster(self):
        self.assertEqual(self.e['2'],{'registration':'4451','name':'松崎祐太郎','grade':'A2','branch':'福岡','birthplace':'宮崎','age':39,'early_race':'10R'})
        self.assertEqual(self.r['1'],{'average_st':.18,'national_win':3.85,'national_2rate':16.4,'local_win':4.64,'local_2rate':27.2,'f_l':''});self.assertIsNone(self.r['6']['average_st']);self.assertEqual(self.m['2'],2)
    def test_motor(self):
        m,b,c,t,l,_=W.motor(self.s,self.e);self.assertEqual(m['1'],{'no':47,'two_rate':70.5});self.assertEqual(b['4'],{'no':71,'two_rate':42.3});self.assertEqual(c['5'],'ペラをたたく。');self.assertEqual(l['1'],{'出足':'○','伸び足':'○','回り足':'△'})
        self.assertEqual(t['1'],'当日1の感触。');self.assertEqual(t['6'],'当日6の感触。')
    def test_pre_inspection(self):
        pre=W.pre_inspection(W.soup(F.timerank_page()),'2026-12-30')
        self.assertEqual(pre['4487'],{'rank':1,'name':'三原 司','motor_no':47,'motor_2rate':40.0,'boat_no':100,'boat_2rate':30.0,'time':6.7})
        m,_,_,_,_,_=W.motor(self.s,self.e)
        self.assertEqual(C.pre_inspection_value(pre,self.e,m)['3']['time'],6.72)
        m['3']['no']=99
        with self.assertRaises(ValueError): C.pre_inspection_value(pre,self.e,m)
        with self.assertRaises(ValueError): C.pre_inspection_value(None,self.e,m,'前検タイム表がない')
        # 開催期間に対象日がない表と、節の合間で表がないページは使わない
        with self.assertRaises(ValueError): W.pre_inspection(W.soup(F.timerank_page()),'2027-01-10')
        with self.assertRaises(ValueError): W.pre_inspection(W.soup('<html><body>次節開催までしばらくお待ちください</body></html>'),'2027-01-02')
    def test_meeting_keeps_only_earlier_races(self):
        x=W.meeting(self.s,self.e,self.days,'2026-12-29',11)['1'];self.assertEqual([(y['day'],y['race'],y['finish']) for y in x],[('20261227',1,'3'),('20261228',1,'5'),('20261228',10,'5'),('20261229',4,'2')])
        x=W.meeting(self.s,self.e,self.days,'2026-12-31',2)['1'];self.assertEqual(x[-1]['st'],'F.01');self.assertEqual(len(x),5)
    def test_course(self):
        v,span=W.course_stats(self.s,self.e);self.assertEqual(span,'2025年12月~2026年11月');self.assertEqual(v['1'][0]['finish_rates'],[25.0,20.0,5.0]);self.assertIsNone(v['6'][5]['finish_rates'])
    def test_recent(self):
        v=W.recent(self.s,self.e,False);self.assertEqual(v['1'],[{'grade':'一般','venue':'徳山','period':'26/12/12~26/12/17','results':'654'},{'grade':'一般','venue':'徳山','period':'26/12/12~26/12/17','results':'1転2'}]);self.assertEqual(W.recent(self.s,self.e,True)['6'][0]['venue'],'若松')
    def test_last10(self):
        v=W.last10(self.s,self.e)['3'];self.assertEqual((v['count'],v['win_rate'],v['average_st']),(10,5.9,.14));self.assertEqual(v['runs'][8],{'runs_ago':2,'course':5,'finish':'5'});self.assertEqual(v['runs'][9]['course'],3)
    def test_score(self):
        r,p=W.score(self.s,self.e);self.assertEqual(r['2'],{'rate':8.6,'rank':1,'early_race':'10R'});self.assertEqual(p['1'][0],{'finish':1,'points':10,'rate':4.83});self.assertEqual(scoring.standing(3.8,p['1']),(5,19));self.assertEqual(scoring.standing(1.25,p['6']),(4,5))
    def test_prediction(self):
        v=W.prediction(self.s);self.assertEqual(v['reporter'],{'entry':'123/456','focus':['3=4<21','3-1<42'],'confidence':None});self.assertEqual((v['jlc_data']['focus'],v['jlc_data']['confidence']),(['2-3-4','2-4-3'],80))
    def test_forecast(self):
        s=W.soup(F.forecast_page());a=W.ability_rows(s,self.e);self.assertEqual(a['3'],{'index':68,'lane_compatibility':{'filled':3,'max':5},'start_power':{'filled':5,'max':8}});self.assertIsNone(a['6']['index'])
        self.assertEqual(W.motor_history(s,self.e)['1'],[{'motor_no':40,'meeting':'前節','racer':'中澤和志','results':'1242'},{'motor_no':40,'meeting':'2節前','racer':'北川潤二','results':'2224'}])
        x=W.expert(s);self.assertEqual(x,{'focus':['3=1-245','3-4=125'],'pit_hunter':None})
    def test_exhibition(self):
        s=W.soup(F.exhibition_page());v=W.times(s,self.e);self.assertEqual((v['exhibition_time']['1'],v['tilt']['1'],v['lap_time']['1'],v['turn_time']['2'],v['weight_adjustment']['1']),(6.8,-.5,None,5.51,0.0));self.assertEqual(W.parts(s,self.e)['3'],'リング×1')
        o,st,t,m=W.start_exhibition(s,self.e);self.assertEqual(o,list('123465'));self.assertEqual(st,{'1':.25,'2':.21,'3':.39,'4':'F.05','6':.14,'5':.22});self.assertEqual(t['4'],'D');self.assertEqual(m['1'],{'average_st':.15,'start_order':3.1})
        w,at=W.weather(s);self.assertEqual((w['direction'],w['wind'],at),('東(追い風)','3m','3R終了時点'))
    def test_before_exhibition(self):
        s=W.soup(F.waiting_page());v=W.times(s,self.e);self.assertEqual(set(v['exhibition_time'].values())|set(v['lap_time'].values()),{None});self.assertEqual(v['weight']['6'],52.8)
        with self.assertRaises(ValueError): W.start_exhibition(s,self.e)
    def test_exhibition_without_scratched_boat(self):
        s=W.soup(F.exhibition_page(out=5));o,st,_,_=W.start_exhibition(s,self.e);self.assertEqual(o,list('12345'));self.assertEqual(len(st),5)
    def test_result(self):
        r,p,t,q=W.result(W.soup(F.result_page()),self.e);self.assertEqual(r['2'],{'finish':'1','name_time':'松崎祐太郎1\'48"5'});self.assertEqual(r['6']['finish'],'F');self.assertEqual(p,[{'combination':'2-1-3','yen':1760}]);self.assertEqual((t,q),('差し',['.07','.08','.05','.02','.05','F.01']))
    def test_wrong_racer_is_refused(self):
        e={**self.e,'1':{**self.e['1'],'name':'別人','registration':'9999'}}
        for f,p in ((W.times,F.exhibition_page()),(W.result,F.result_page()),(W.motor_history,F.forecast_page())):
            with self.assertRaises(ValueError): f(W.soup(p),e)

class Rules(unittest.TestCase):
    def test_items_are_unique(self):
        self.assertEqual(len(C.ALL),len(set(C.ALL)));self.assertEqual(len(C.ALL),49)
        for name in ('motor_previous_evaluation','pre_inspection_time','exhibition_rating','latest_comments','boat_rate','recent_national','recent_local','weight'):
            self.assertIn(name,C.ALL)
    def test_unavailable_items_stay_missing_with_reason(self):
        f={}
        C.set_unavailable(f,'archive')
        for name in ('motor_previous_evaluation','exhibition_rating'):
            self.assertEqual(f[name]['status'],'missing');self.assertIsNone(f[name]['value']);self.assertTrue(f[name]['detail'])
        f['exhibition_rating']={'status':'verified','value':{'1':7},'phase':'archive'}
        C.set_unavailable(f,'archive');self.assertEqual(f['exhibition_rating']['status'],'verified')
    def test_early_values_are_kept(self):
        old={'comments':{'status':'verified','value':'朝','phase':'morning'}};self.assertEqual(C.merge(old,{'comments':{'status':'verified','value':'後','phase':'archive'}},'archive')['comments']['value'],'朝')
        old={'score_rate':{'status':'verified','value':1,'phase':'morning'}};self.assertEqual(C.merge(old,{'score_rate':{'status':'verified','value':2,'phase':'live'}},'live')['score_rate']['value'],2)
    def test_wind_label_conflict(self):
        t={'全体':{'races':500,'course1_range':[40,50],'win_rates':{'1':45.0}}};self.assertEqual(wind.match(t,{'direction':'東(追い風)','wind':'3m'})['relation'],'追い風')
        with self.assertRaises(ValueError): wind.match(t,{'direction':'東(向い風)','wind':'3m'})
    def test_weather_time(self):
        self.assertTrue(C.before_race('3R終了時点',4,'締切'));self.assertFalse(C.before_race('4R終了時点',4,'締切'));self.assertTrue(C.before_race('16:24現在',5,'17:19'));self.assertFalse(C.before_race('16:24現在',5,'締切'));self.assertFalse(C.before_race('時点不明',5,'17:19'))
    def test_scratched(self):
        odds={c:(None if '6' in c else 10.0) for c in C.COMBOS};f={'exhibition_time':{'value':{**{k:6.8 for k in '12345'},'6':None},'status':'partial'},'odds':{'value':{'combinations':odds},'source':'x'},'entry_order':{'value':list('12345'),'status':'partial'}}
        C.set_scratched(f,'live');self.assertEqual(f['scratched']['value'],['6']);self.assertEqual(f['entry_order']['status'],'verified');self.assertEqual(f['exhibition_time']['status'],'verified')
    def test_battle(self):
        e,_,_=W.roster(W.soup(F.entry_page()));r,p=W.score(W.soup(F.entry_page()),e);reg={k:x['registration'] for k,x in e.items()};points={str(i):{'rate':5.0 if i<18 else 1.0} for i in range(40)}
        b=scoring.battle(4,{4:reg},{4:r},{4:p},points,True,False)['boats'];self.assertEqual(b['2']['label'],'安全圏');self.assertEqual(b['1']['label'],'届かない')
        points={str(i):{'rate':4.3} for i in range(40)};b=scoring.battle(4,{4:reg},{4:r},{4:p},points,True,False)['boats'];self.assertEqual((b['1']['label'],b['1']['condition'],b['1']['needed_points']),('勝負駆け','2着以内',7))
        r['6']['rate']=None;p['6']=[{**x,'rate':None} for x in p['6']];self.assertEqual(scoring.battle(4,{4:reg},{4:r},{4:p},points,True,False)['boats']['6']['label'],'対象外')

class Form(unittest.TestCase):
    def test_period_stats(self):
        import form
        row=lambda d,v,t,a,b:[d,v,'1',t,f'4001:{a}',f'4002:{b}','4003:3:0.20','','','']
        rows=[row('2026-12-20','21','逃げ','1:0.10','2:0.15'),row('2026-10-20','24','差し','2:0.20','1:0.10'),row('2026-10-21','24','まくり','F:F.01','K:'),row('2026-12-31','21','逃げ','1:0.10','2:0.15')]
        e={str(i):{'registration':str(4000+i)} for i in range(1,7)};t=form.table(rows,e,'2026-12-31','21')
        a=t['1'];self.assertEqual((a['1か月']['starts'],a['1か月']['escape_rate'],a['3か月']['starts'],a['3か月']['fl'],a['3か月']['escape_rate'],a['3か月']['lost_to']),(1,100.0,2,1,50.0,{'差し':50.0}))
        b=t['2']['3か月'];self.assertEqual((b['starts'],b['win_rate'],b['let_inner_escape_rate'],b['average_st'],b['st_rank']),(2,50.0,50.0,.125,1.5));self.assertEqual(t['2']['当地1年']['starts'],1)
        self.assertEqual(form.table(rows,e,'2026-12-31','21',list('213456'))['1']['1年']['starts'],0);self.assertEqual(t['6']['1年']['win_rate'],None)

if __name__=='__main__': unittest.main()
