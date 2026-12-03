"""Write reproducible results from the final prototype, not PR7's historical report."""
from pathlib import Path
import sys,json,csv
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tests.cases import run_case,NAMES
from motoride import recommend
from motoride.data import PROFILES,TRIPS,EVAL_APPLICATIONS,AS_OF
from motoride.prototype import filter_candidates
from datetime import timedelta

def main():
    tests=[run_case(i) for i in range(1,len(NAMES)+1)]
    evaluation=[]
    for profile in PROFILES[:3]:
        uid=profile['user_id'];filters={'city':profile['city']}
        result=recommend(uid,filters)
        candidates,_=filter_candidates(profile,TRIPS,filters,AS_OF)
        top5=[r['trip_id'] for r in result['items'][:5]]
        baseline=[t['trip_id'] for t in sorted(candidates,key=lambda t:(t['start_at'],t['trip_id']))[:5]]
        relevant={a['trip_id'] for a in EVAL_APPLICATIONS if a['user_id']==uid and AS_OF<a['created_at']<=AS_OF+timedelta(hours=24)}
        assert len(top5)==len(baseline)==5
        hits=len(set(top5)&relevant)
        evaluation.append(dict(user_id=uid,top5=top5,relevant=sorted(relevant),precision5=hits/5,recall5=hits/len(relevant),baseline_precision5=len(set(baseline)&relevant)/5))
    summary=dict(version='content-v2-guarded',tests=tests,passed=sum(t['ok'] for t in tests),total=len(tests),evaluation=evaluation,precision5=sum(e['precision5'] for e in evaluation)/3,baseline_precision5=sum(e['baseline_precision5'] for e in evaluation)/3,recall5=sum(e['recall5'] for e in evaluation)/3)
    folder=ROOT/'results';folder.mkdir(exist_ok=True)
    (folder/'evaluation.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    with (folder/'tests.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(tests[0]));writer.writeheader();writer.writerows(tests)
    print(f"Scenarios: {summary['passed']}/{summary['total']}; Precision@5: {summary['precision5']:.4f}; baseline: {summary['baseline_precision5']:.4f}; Recall@5: {summary['recall5']:.4f}")
    if summary['passed']!=summary['total']:raise SystemExit('A scenario failed; inspect results/evaluation.json')

if __name__=='__main__':main()
