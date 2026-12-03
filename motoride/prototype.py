"""C5 guards + C6 content ranker. Standard library only."""
from .data import *
import queue
import threading

# Limit abandoned slow workers; a late response is never consumed by another request.
_SLOTS = threading.BoundedSemaphore(2)

def call_with_deadline(ranker, features, budget_s):
    if not valid_number(budget_s) or budget_s <= 0:
        raise ValueError('invalid_budget')
    if not _SLOTS.acquire(blocking=False):
        raise TimeoutError('ranker_busy')
    mailbox = queue.Queue(maxsize=1)
    def work():
        try:
            mailbox.put((True, ranker(features)))
        except Exception as error:
            mailbox.put((False, error))
        finally:
            _SLOTS.release()
    threading.Thread(target=work, daemon=True).start()
    try:
        ok, value = mailbox.get(timeout=budget_s)
    except queue.Empty:
        raise TimeoutError('ranker_deadline')
    if not ok:
        raise ValueError('ranker_error: ' + type(value).__name__)
    return value

def tokens(text):
    return Counter(re.findall(r"[а-яіїєґa-z]+", text.casefold()))

def cosine(a, b):
    denominator = math.sqrt(sum(v*v for v in a.values()) * sum(v*v for v in b.values()))
    return sum(v*b.get(k, 0) for k,v in a.items())/denominator if denominator else 0.0

def valid_number(value):
    return isinstance(value, (int,float)) and not isinstance(value,bool) and math.isfinite(value)

def validate_profile(profile):
    return bool(profile.get('city')) and profile.get('experience') in EXPERIENCE and valid_number(profile.get('preferred_distance_km')) and profile['preferred_distance_km'] > 0

def filter_candidates(profile, trips, filters, now):
    candidates, excluded = [], {}
    for trip in trips:
        reason = None
        if trip.get('status') != 'Відкрита': reason = 'not_open'
        elif not isinstance(trip.get('start_at'),datetime) or trip['start_at'].tzinfo is None or trip['start_at'] <= now: reason = 'not_future'
        elif not all(valid_number(trip.get(k)) for k in ['distance_km','duration_min','max_participants','accepted_count']): reason = 'missing_or_invalid_number'
        elif trip['distance_km'] <= 0 or trip['duration_min'] <= 0 or trip['max_participants'] < 2 or trip['accepted_count'] < 0: reason = 'invalid_range'
        elif not isinstance(trip['max_participants'],int) or not isinstance(trip['accepted_count'],int): reason = 'noninteger_capacity'
        elif 1 + trip['accepted_count'] >= trip['max_participants']: reason = 'full'
        elif trip.get('difficulty') not in DIFFICULTY or not trip.get('title') or not trip.get('start_city'): reason = 'missing_content'
        elif filters.get('city') and trip['start_city'] != filters['city']: reason = 'city_filter'
        elif filters.get('max_distance') is not None and trip['distance_km'] > filters['max_distance']: reason = 'distance_filter'
        elif any(term.casefold() in trip['title'].casefold() for term in filters.get('exclude_terms', [])): reason = 'explicit_exclusion'
        if reason: excluded[trip['trip_id']] = reason
        else: candidates.append(trip)
    return candidates, excluded

def prepare_features(profile, candidates, trips, events, now):
    catalog = {trip['trip_id']:trip for trip in trips}
    participated = {e['trip_id'] for e in events if e['user_id']==profile['user_id'] and e['event_type']=='Участь' and e['event_at']<=now}
    # По одній актуальній оцінці на поїздку; майбутні події ігноруються.
    ratings = {}
    for e in sorted(events,key=lambda e:e['event_at']):
        if e['user_id']==profile['user_id'] and e['event_type']=='Оцінка' and e['event_at']<=now and e['trip_id'] in participated:
            if valid_number(e.get('rating')) and 1 <= e['rating'] <= 5:
                ratings[e['trip_id']] = e['rating']
    liked = [catalog[tid] for tid,rating in ratings.items() if rating>=4 and tid in catalog and valid_number(catalog[tid].get('distance_km'))]
    if not liked: return None
    target_distance = .7*profile['preferred_distance_km'] + .3*sum(t['distance_km'] for t in liked)/len(liked)
    interest_vector = tokens(profile.get('interests',''))
    for trip in liked: interest_vector.update(tokens(trip['title']))
    features=[]
    for trip in candidates:
        features.append(dict(trip_id=trip['trip_id'],
            distance=max(0.0,1-abs(trip['distance_km']-target_distance)/target_distance),
            text=cosine(interest_vector,tokens(trip['title'])),
            city=float(profile['city']==trip['start_city']),
            experience=1-abs(EXPERIENCE[profile['experience']]-DIFFICULTY[trip['difficulty']])/2))
    return features

def rank_content(features):
    # C6: лише підготовлені ознаки. Статуси, заявки та місця C6 не змінює.
    rows=[dict(trip_id=f['trip_id'],score=round(sum(WEIGHTS[k]*f[k] for k in WEIGHTS),6)) for f in features]
    return sorted(rows,key=lambda r:(-r['score'],r['trip_id']))

def validate_response(rows, candidates):
    expected={t['trip_id'] for t in candidates}
    if not isinstance(rows,list) or len(rows)!=len(expected): raise ValueError('incomplete_output')
    if any(not isinstance(r,dict) for r in rows): raise ValueError('invalid_row')
    ids=[r.get('trip_id') for r in rows]
    if len(set(ids))!=len(ids) or set(ids)!=expected: raise ValueError('invalid_ids')
    scores=[r.get('score') for r in rows]
    if not all(valid_number(s) and 0<=s<=1 for s in scores): raise ValueError('invalid_score')
    if scores!=sorted(scores,reverse=True): raise ValueError('invalid_order')

def recommend(user_id, filters=None, *, trips=None, events=None, ranker=rank_content, now=AS_OF, budget_s=1.0):
    trips = TRIPS if trips is None else trips
    events = EVENTS if events is None else events
    filters = {} if filters is None else filters
    profile=next((p for p in PROFILES if p['user_id']==user_id),None)
    result=dict(user_id=user_id,mode=None,reason=None,items=[],excluded={},model_version=None)
    if profile is None or not validate_profile(profile):
        result.update(mode='blocked',reason='invalid_profile'); return result
    if not isinstance(filters, dict):
        result.update(mode='blocked',reason='invalid_filter'); return result
    if filters.get('max_distance') is not None and (not valid_number(filters['max_distance']) or filters['max_distance'] <= 0):
        result.update(mode='blocked',reason='invalid_filter'); return result
    if filters.get('city') is not None and not isinstance(filters['city'], str):
        result.update(mode='blocked',reason='invalid_filter'); return result
    exclusions = filters.get('exclude_terms', [])
    if not isinstance(exclusions,list) or any(not isinstance(s,str) or not s.strip() for s in exclusions):
        result.update(mode='blocked',reason='invalid_filter'); return result
    # A bag of words cannot safely interpret negation: do not infer a restriction.
    if {'без','не'}.intersection(tokens(profile.get('interests',''))):
        result.update(mode='review',reason='text_requires_review'); return result
    candidates, result['excluded'] = filter_candidates(profile,trips,filters,now)  # DP-04 у C5.
    if not candidates:
        result.update(mode='empty',reason='no_candidates'); return result
    features=prepare_features(profile,candidates,trips,events,now)
    reason='cold_start'
    if features is not None:
        try:
            rows=call_with_deadline(ranker, features, budget_s)
            validate_response(rows,candidates)
            result.update(mode='content',reason='ok',items=rows,model_version='content-v2-guarded')
        except (TimeoutError,ValueError,TypeError,KeyError) as error:
            reason=type(error).__name__+': '+str(error)
    if result['mode'] is None:   # DP-05: запасний режим; score не вигадується.
        rows=[dict(trip_id=t['trip_id'],score=None) for t in sorted(candidates,key=lambda t:(t['start_at'],t['trip_id']))]
        result.update(mode='fallback',reason=reason,items=rows)
    for position,row in enumerate(result['items'],1): row['position']=position
    return result

