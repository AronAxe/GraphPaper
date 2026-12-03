"""Opt-in live metadata smoke test. Uses a public query, no model calls or saved keys."""
from __future__ import annotations
import json
import re
from pathlib import Path
import sys
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from graphpaper.science_models import ResearchPlan
from graphpaper.scholarly import ScholarlyClient,NAMES


def sanitized_error(exc):
    message=str(exc)
    message=re.sub(r'https?://\S+', '[request URL omitted]', message)
    message=re.sub(r'(?i)\bBearer\s+\S+', 'Bearer [redacted]', message)
    message=re.sub(r'(?i)\b(api[_-]?key|authorization|access[_-]?token)([\s\"\x27]*[:=][\s\"\x27]*)[^\s,;\"\x27]+', r'\1\2[redacted]', message)
    return type(exc).__name__+': '+message[:400]


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',default=str(ROOT/'test-results/scholarly-live.json'))
    parser.add_argument('--semantic',action='store_true',help='Also smoke-test OpenAlex semantic search alongside keyword searches (two results per request).')
    args=parser.parse_args()
    client=ScholarlyClient()
    checks=[]
    cases=[(db,'keywords') for db in NAMES]
    if args.semantic:cases.append(('openalex','semantic'))
    for db,mode in cases:
        query='How does sleep affect working memory in adults?' if mode=='semantic' else 'working memory'
        plan=ResearchPlan(question=query,databases=[db],per_database=2,search_mode=mode)
        print('LIVE METADATA',db,mode,flush=True)
        try:
            records,log=client.search(db,query,plan)
            ok=0<len(records)<=2 and not log.get('incomplete',False)
            checks.append({'database':db,'mode':mode,'ok':ok,'retrieved':len(records),'total_hits':log['total_hits'],
                'query':log['query'],'capped':log['truncated'],
                'identifiers':[{'doi':r.metadata.doi,'pmid':r.metadata.pmid,'arxiv':r.metadata.arxiv_id,
                    'openalex':r.metadata.openalex_id,'semantic_scholar':r.metadata.semantic_scholar_id} for r in records[:2]],
                'scopes':[r.metadata.content_scope for r in records[:2]],'incomplete':log.get('incomplete',False),
                'warnings':log.get('warnings',[]),'error':'' if ok else 'Expected one or two usable records from a completed public-query response.'})
        except Exception as exc:
            checks.append({'database':db,'mode':mode,'ok':False,'retrieved':0,'error':sanitized_error(exc)})
        print(json.dumps(checks[-1],ensure_ascii=False),flush=True)
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'live_metadata':True,'live_models':False,
        'api_keys_used':False,'semantic_requested':args.semantic,'ok':all(c['ok'] for c in checks),
        'successful_checks':sum(c['ok'] for c in checks),'checks':checks}
    out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('REPORT',out,flush=True)
    # Provider throttling is recorded, not conflated with a failing local parser.
    if not any(c['ok'] and c.get('retrieved') for c in checks):raise SystemExit(1)

if __name__=='__main__':main()
