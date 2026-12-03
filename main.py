"""Run from the repository root: python main.py --user U001 --city Відень"""
import argparse
import json
from motoride import recommend

def main():
    parser=argparse.ArgumentParser(description='MotoRide content-based recommendation prototype')
    parser.add_argument('--user',default='U001')
    parser.add_argument('--city',default='Відень')
    parser.add_argument('--max-distance',type=float)
    parser.add_argument('--exclude',action='append',default=[],help='Explicit substring exclusion for trip titles')
    args=parser.parse_args()
    result=recommend(args.user,{'city':args.city,'max_distance':args.max_distance,'exclude_terms':args.exclude})
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
