import math
import re
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from time import perf_counter
from copy import deepcopy

# Фіксований час робить результат відтворюваним при повторному запуску.
AS_OF = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
MODEL_VERSION = 'content-v2-guarded'
WEIGHTS = {'distance': 0.35, 'text': 0.30, 'city': 0.20, 'experience': 0.15}
EXPERIENCE = {'Початковий': 0, 'Середній': 1, 'Високий': 2}
DIFFICULTY = {'Низька': 0, 'Середня': 1, 'Висока': 2}

PROFILES = [
    dict(user_id='U001', city='Відень', experience='Початковий', preferred_distance_km=80, interests='озеро парк спокій'),
    dict(user_id='U002', city='Інсбрук', experience='Високий', preferred_distance_km=220, interests='гори перевал серпантин'),
    dict(user_id='U003', city='Грац', experience='Середній', preferred_distance_km=140, interests='ліс замок пагорби'),
    dict(user_id='U004', city='Відень', experience='Початковий', preferred_distance_km=80, interests='озеро парк'),
]

def make_trip(tid, city, title, distance, difficulty, day, status='Відкрита', capacity=6, accepted=2):
    return dict(trip_id=tid, organizer_id='ORG-' + city, title=title, start_city=city,
                start_at=AS_OF + timedelta(days=day), distance_km=distance,
                duration_min=None if distance is None else round(distance * 1.4),
                difficulty=difficulty, max_participants=capacity,
                accepted_count=accepted, status=status)

TRIPS = []
# Дати навмисно відрізняються від відповідності інтересам.
for prefix, city, descriptions in [
    ('T1', 'Відень', [('озеро парк спокій',80,'Низька'), ('парк озеро',90,'Низька'),
                     ('спокій парк',65,'Низька'), ('ліс замок',140,'Середня'),
                     ('гори серпантин',240,'Висока'), ('перевал гори',270,'Висока')]),
    ('T2', 'Інсбрук', [('гори перевал серпантин',220,'Висока'), ('перевал гори',235,'Висока'),
                       ('серпантин гори',200,'Висока'), ('ліс замок',145,'Середня'),
                       ('озеро парк',85,'Низька'), ('парк спокій',60,'Низька')]),
    ('T3', 'Грац', [('ліс замок пагорби',140,'Середня'), ('замок пагорби',155,'Середня'),
                    ('ліс пагорби',125,'Середня'), ('озеро парк',80,'Низька'),
                    ('перевал гори',240,'Висока'), ('парк спокій',60,'Низька')])]:
    for i, (title, distance, difficulty) in enumerate(descriptions, 1):
        TRIPS.append(make_trip(prefix + f'{i:02d}', city, title, distance, difficulty, 8-i))

TRIPS += [
    make_trip('T901','Відень','озеро парк спокій',80,'Низька',2,status='Скасована'),
    make_trip('T902','Відень','озеро парк спокій',80,'Низька',2,accepted=5),
    make_trip('T903','Відень','озеро парк спокій',80,'Низька',-1),
    make_trip('T904','Відень','озеро парк спокій',None,'Низька',2),
]

EVENTS = []
for i,(uid,city,title,distance,difficulty,rating) in enumerate([
    ('U001','Відень','озеро парк',75,'Низька',5),
    ('U001','Відень','парк спокій',100,'Низька',4),
    ('U002','Інсбрук','гори перевал',220,'Висока',5),
    ('U002','Інсбрук','серпантин гори',250,'Висока',4),
    ('U003','Грац','ліс замок',140,'Середня',5),
    ('U003','Грац','пагорби замок',160,'Середня',4),
],1):
    tid=f'H{i:03d}'
    TRIPS.append(make_trip(tid,city,title,distance,difficulty,-20+i,status='Завершена'))
    EVENTS.append(dict(event_id=f'E{i:02d}A',user_id=uid,trip_id=tid,event_type='Участь',event_at=AS_OF-timedelta(days=12-i),rating=None))
    EVENTS.append(dict(event_id=f'E{i:02d}B',user_id=uid,trip_id=tid,event_type='Оцінка',event_at=AS_OF-timedelta(days=12-i,hours=-1),rating=rating))

# Окремі майбутні події оцінювання. Цей набір НЕ передається моделі.
# Це вручну задані умовні заявки після показу, а не прогнози алгоритму.
EVAL_APPLICATIONS = [
    dict(application_id=f'A{i:03d}',user_id=uid,trip_id=tid,created_at=AS_OF+timedelta(hours=3+i))
    for i,(uid,tid) in enumerate([
        ('U001','T101'),('U001','T102'),('U001','T103'),
        ('U002','T201'),('U002','T202'),('U002','T203'),
        ('U003','T301'),('U003','T302'),
    ],1)
]
