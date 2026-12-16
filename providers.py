"""Courts & Cases adapter. Metadata and attributed outcome excerpts only."""
import re
from urllib.parse import urlparse
import httpx
from fastapi import HTTPException
BASE='https://courtsandcases.com/api/v1'
async def cc_fetch(path,params=None):
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            r=await client.get(BASE+path,params=params)
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError,ValueError):
        raise HTTPException(503,'Courts & Cases is unavailable. Retry later; no cases were invented.')
def unwrap(obj):
    if isinstance(obj,dict):
        for k in ('case','data','result'):
            if isinstance(obj.get(k),dict): return obj[k]
    return obj

def normalize(row):
    if not isinstance(row,dict) or row.get('withheld'): return None
    ident=str(row.get('case_id') or row.get('id') or '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,115}',ident): return None
    url=row.get('url') or row.get('case_url')
    if not isinstance(url,str) or urlparse(url).scheme!='https' or urlparse(url).hostname not in ('courtsandcases.com','www.courtsandcases.com'): url=None
    court=row.get('court'); court=court.get('name') if isinstance(court,dict) else court
    outcome=row.get('outcome'); label=outcome.get('label') or outcome.get('value') or outcome.get('type') if isinstance(outcome,dict) else outcome
    citations=row.get('reported_citations') or row.get('citations') or []
    if not isinstance(citations,list): citations=[citations]
    citations=[str(x) for x in citations if isinstance(x,(str,int))]
    if row.get('neutral_citation'): citations.insert(0,str(row['neutral_citation']))
    return {'id':'cc_'+ident,'title':row.get('title') or 'Untitled judgment','court':{'name':court},'decision_date':row.get('decision_date') or row.get('date'),'case_number':row.get('case_number'),'citations':citations,'disposal':label if isinstance(label,str) else None,'html_url':url,'source':{'attribution':'Courts & Cases — published case metadata and attributed outcome excerpt','pdf_url':None},'provider':'Courts & Cases'}

async def cc_search(q,court=''):
    suffix={'SCIN01':' Supreme Court','GJHC01':' Gujarat High Court'}.get(court,'')
    payload=await cc_fetch('/search',{'q':q[:200-len(suffix)]+suffix,'limit':10})
    rows=payload if isinstance(payload,list) else next((payload[k] for k in ('results','data','cases','judgments','matches') if isinstance(payload.get(k),list)),None) if isinstance(payload,dict) else None
    if rows is None: raise HTTPException(502,'Courts & Cases returned an unrecognized search response.')
    out=[x for row in rows if (x:=normalize(row))]
    if rows and not out: raise HTTPException(502,'Courts & Cases returned unrecognized case identifiers.')
    if court:
        name={'SCIN01':'supreme court','GJHC01':'gujarat'}[court]
        out=[x for x in out if name in str(x['court']['name']).lower()]
    return {'data':out,'provider':'Courts & Cases','match':'Provider search; limited metadata coverage'}

async def cc_case(case_id):
    raw=unwrap(await cc_fetch('/cases/'+case_id.removeprefix('cc_')))
    if not isinstance(raw,dict) or raw.get('withheld'): raise HTTPException(404,'Case unavailable or withheld.')
    raw=dict(raw);raw.setdefault('case_id',case_id.removeprefix('cc_'))
    meta=normalize(raw)
    if not meta: raise HTTPException(502,'Unrecognized case response.')
    outcome=raw.get('outcome'); excerpt=None
    if isinstance(outcome,dict):
        excerpt=next((outcome[k] for k in ('sentence','evidence_sentence','source_sentence','evidence','quote','excerpt') if isinstance(outcome.get(k),str)),None)
    if not excerpt: excerpt=next((raw[k] for k in ('outcome_sentence','outcome_evidence','outcome_excerpt') if isinstance(raw.get(k),str)),None)
    return meta,excerpt
