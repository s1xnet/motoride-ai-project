"""Regression expectations from PR7 plus guarded-input checks."""
from copy import deepcopy
from time import perf_counter,sleep
import motoride.prototype as m
from motoride.data import AS_OF,TRIPS,EVENTS,PROFILES,make_trip

def first(result):return result['items'][0]['trip_id'] if result['items'] else None

def run_case(index):
    user='U001';filters={'city':'Відень'};kwargs={};expected_mode='content';expected_first='T101'
    notes='';before_profiles=m.PROFILES
    if index==2:user='U002';filters={'city':'Інсбрук'};expected_first='T201'
    elif index==3:user='U003';filters={'city':'Грац'};expected_first='T301'
    elif index==4:user='U004';expected_mode='fallback';expected_first='T106'
    elif index==5:
        def unavailable(features):raise TimeoutError('simulated_unavailable')
        kwargs['ranker']=unavailable;expected_mode='fallback';expected_first='T106'
    elif index in (6,10,11):
        def malformed(features):
            rows=m.rank_content(features)
            if index==6:rows[0]['trip_id']='UNKNOWN'
            elif index==10:rows[0]['score']=float('nan')
            else:rows=rows[:-1]
            return rows
        kwargs['ranker']=malformed;expected_mode='fallback';expected_first='T106'
    elif index==7:filters={'city':'Лінц'};expected_mode='empty';expected_first=None
    elif index==8:user='UNKNOWN';filters={};expected_mode='blocked';expected_first=None
    elif index==12:filters['max_distance']=70;expected_first='T103'
    elif index in (13,17):
        trips=[t for t in TRIPS if t['trip_id'].startswith('H')]+[
            make_trip('X101','Відень','озеро парк спокій фестиваль',80,'Низька',3),
            make_trip('X102','Відень','тиха прогулянка біля водойми',80,'Низька',3)]
        kwargs['trips']=trips
        if index==13:
            m.PROFILES=deepcopy(PROFILES);m.PROFILES[0]['interests']='озеро парк спокій без фестивалю'
            expected_mode='review';expected_first=None;notes='Negation is guarded, not understood automatically.'
        else:filters['exclude_terms']=['фестивал'];expected_first='X102'
    elif index==14:filters['max_distance']='100';expected_mode='blocked';expected_first=None
    elif index==15:
        def slow(features):sleep(.25);return m.rank_content(features)
        kwargs.update(ranker=slow,budget_s=.05);expected_mode='fallback';expected_first='T106'
    elif index==16:
        kwargs['trips']=[t for t in TRIPS if t['trip_id'] in {'T901','T902','T903','T904'}]
        expected_mode='empty';expected_first=None
    elif index==18:
        from datetime import timedelta
        kwargs['events']=deepcopy(EVENTS)+[
            dict(event_id='F1',user_id='U001',trip_id='T106',event_type='Участь',event_at=AS_OF+timedelta(hours=1),rating=None),
            dict(event_id='F2',user_id='U001',trip_id='T106',event_type='Оцінка',event_at=AS_OF+timedelta(hours=2),rating=5)]
    try:
        start=perf_counter();actual=m.recommend(user,filters,**kwargs);elapsed=perf_counter()-start
        ok=actual['mode']==expected_mode and first(actual)==expected_first
        if index==9:
            bad={'T901','T902','T903','T904'}
            ok=ok and bad.issubset(actual['excluded']) and not bad.intersection(r['trip_id'] for r in actual['items'])
        if index==14:ok=ok and actual['reason']=='invalid_filter'
        if index==15:
            ok=ok and elapsed < .20 and 'ranker_deadline' in actual['reason']
            notes='Test budget 0.05 s; worker sleeps 0.25 s; permitted scheduling margin <0.20 s.'
            sleep(.30)
        if index==18:ok=ok and actual['items']==m.recommend(user,filters)['items']
        return dict(case=index,name=NAMES[index-1],expected=expected_mode+'; '+str(expected_first),actual=actual['mode']+'; '+str(first(actual)),ok=ok,elapsed_s=round(elapsed,4),notes=notes)
    finally:m.PROFILES=before_profiles

NAMES=['Коротка спокійна поїздка','Гірський маршрут','Ліс і замки','Без історії','Компонент недоступний','Сторонній ID','Немає кандидатів','Невідомий профіль','Відсів чотирьох непридатних поїздок','Нечисловий скор','Неповна відповідь','Фільтр до 70 км','Заперечення у тексті','Рядок замість числа','Дедлайн очікування','Усі кандидати непридатні','Явне виключення фестивалю','Майбутні події не впливають']
