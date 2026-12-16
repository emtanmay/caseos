"""Bounded multi-provider research; no raw personal narratives leave browser."""
from laws import COURTS
from matching import fuse,bounded
import asyncio, json, re
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from urllib.parse import urlparse

router=APIRouter()
TOPICS=json.loads(Path(__file__).with_name('topics.json').read_text())
class FocusRequest(BaseModel):
    court: str = ""
    topic: str = Field(max_length=30)
    public_query: str = Field(default='',max_length=120)
    use_ai: bool = True
    focus: Literal["overview", "evidence", "outcomes", "counterarguments", "remedies", "custom"] = "overview"
    public_question: str = Field(default="", max_length=180)

def safe_link(value):
    if not isinstance(value,str):return None
    try:
        u=urlparse(value)
        return value if u.scheme=='https' and u.hostname and not u.username and not u.password else None
    except ValueError:return None

def identity(m):
    # Conservative cross-provider dedupe only when title + date + court are available.
    court=m.get('court') or {}; court=court.get('name') if isinstance(court,dict) else court
    title=re.sub(r'[^a-z0-9]+','',str(m.get('title') or '').lower())
    date=str(m.get('decision_date') or '')[:10]; court=re.sub(r'[^a-z0-9]+','',str(court or '').lower())
    return (title,date,court) if title and date and court else ('id',str(m.get('id')))

def normalize_match(m,provider):
    if not isinstance(m,dict) or m.get('withheld'):return None
    ident=str(m.get('id') or '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,120}',ident):return None
    src=m.get('source') if isinstance(m.get('source'),dict) else {}
    court=m.get('court'); court=court.get('name') if isinstance(court,dict) else court
    title=str(m.get('title') or 'Untitled judgment')[:500]
    return {'id':ident,'title':title,'court':str(court or 'Court not supplied'),'decision_date':m.get('decision_date'),'disposal':m.get('disposal') if isinstance(m.get('disposal'),str) else None,'provider':provider,'url':safe_link(src.get('pdf_url')) or safe_link(m.get('html_url')),'attribution':str(src.get('attribution') or provider),'raw':m}

@router.get('/api/topics')
def topics():return TOPICS

@router.post('/api/understand')
async def understand(req:FocusRequest):
    return await retrieve_cases(req)

async def retrieve_cases(req,automatic=None):
    from app import fetch,cc_search,cc_case,rank_evidence,synthesize
    if req.court and req.court not in COURTS:raise HTTPException(400,"Unknown court")
    if req.topic not in TOPICS and req.topic!='other':raise HTTPException(400,'Choose a legal topic.')
    if req.topic=='other':
        query=req.public_query.strip()
        if len(query)<3:raise HTTPException(400,'Enter general legal search terms without personal details.')
        topic={'label':'Other legal issue','queries':[query],'questions':['Relevant written agreements or notices','Payment or other supporting records','Timeline and dates of key events'],'route':'An advocate can help establish applicable law and jurisdiction.'}
    else:topic=TOPICS[req.topic]
    queries=list(topic['queries']); public=queries[0]
    followups={"evidence":"documentary evidence and burden of proof", "outcomes":"court reasoning and final disposition", "counterarguments":"claim dismissed objections and procedural grounds", "remedies":"relief granted remedies and jurisdiction"}
    question=followups.get(req.focus, '')
    if req.focus=='custom':
        question=req.public_question.strip()
        if len(question)<3:raise HTTPException(400,'Enter a general legal question without private details.')
    if question:
        queries=[public, (public+' '+question)[:300]]
    if automatic:queries=automatic
    async def retrieve(provider,q):
        try:
            d=await (cc_search(q) if provider=='Courts & Cases' else fetch('/judgments/search',{'q':q,'limit':40,**({'court':req.court} if req.court else {})}))
            rows=d.get('data',[])
            return provider,[x for m in rows if (x:=normalize_match(m,provider))],None
        except (HTTPException,TypeError,ValueError,AttributeError) as e:return provider,[],getattr(e,'status_code',502)
    # Two related queries across both sources. The APIs have different coverage.
    jobs=[bounded(retrieve(p,q),6,(p,[],504)) for p in (('Kanoon.dev',) if req.court else ('Courts & Cases','Kanoon.dev')) for q in (queries[:2] if automatic and p=='Courts & Cases' else queries)]
    results=await asyncio.gather(*jobs)
    status={p:{'successful':0,'failed':0,'returned':0} for p in ('Courts & Cases','Kanoon.dev')}
    unique={}; seen_ids=set()
    # Prefer full judgment source for confirmed cross-provider duplicates.
    for p,rows,error in sorted(results,key=lambda r:r[0]!='Kanoon.dev'):
        s=status[p]; s['failed' if error else 'successful']+=1;s['returned']+=len(rows)
        for m in rows:
            key=(p,m['id'])
            if key in seen_ids:continue
            seen_ids.add(key);unique.setdefault(identity(m),m)
    matches=list(unique.values())
    if automatic:
        scores=fuse([rows for _,rows,_ in results])
        matches.sort(key=lambda m:-scores[m['id']])
    # Interleave providers so evidence is not dominated by one source.
    groups=[[m for m in matches if m['provider']==p] for p in status]
    mixed=[g[i] for i in range(max(map(len,groups),default=0)) for g in groups if i<len(g)][:50]
    async def read(m):
        try:
            if m['provider']=='Courts & Cases':
                meta,excerpt=await cc_case(m['id']); m['url']=safe_link(meta.get('html_url')) or m['url'];m['disposal']=meta.get('disposal') or m['disposal']
                return [{'case_id':m['id'],'title':m['title'],'text':excerpt[:1800],'page':None,'html_url':m['url'],'attribution':m['attribution'],'evidence_type':'Provider-attributed outcome excerpt'}] if excerpt else []
            d=await fetch('/judgments/'+m['id']+'/text'); rows=[]
            for page in d.get('pages',[])[:300]:
                text=' '.join(str(page.get('text','')).split())
                for i in range(0,len(text),900):
                    part=text[max(0,i-100):i+900]
                    if len(part)>40:rows.append({'case_id':m['id'],'title':m['title'],'text':part,'page':page.get('number'),'pdf_url':m['url'],'attribution':m['attribution'],'evidence_type':'Judgment text (machine extracted)'})
            return rank_evidence(rows,' '.join(queries))[:2]
        except (HTTPException,TypeError,ValueError,AttributeError):return []
    # Keep detail retrieval bounded per provider, even when only one source responds.
    selected=[];counts={}
    for m in mixed:
        p=m['provider']
        if counts.get(p,0)>=(6 if automatic and p=='Kanoon.dev' else 4):continue
        counts[p]=counts.get(p,0)+1;selected.append(m)
    evidence_sets=await asyncio.gather(*(bounded(read(m),8,[]) for m in selected))
    evidence=rank_evidence([e for rows in evidence_sets for e in rows], ' '.join(queries))[:12]
    for i,e in enumerate(evidence,1):e['id']=f'E{i}'
    findings=[];notice='AI not requested. Review source evidence below.'
    if req.use_ai and evidence:findings,notice=await synthesize(' '.join(queries),evidence)
    elif not evidence:notice='No supporting passages could be retrieved. Case listings are not sufficient to explain an outcome.'
    for m in mixed:m.pop('raw',None)
    return {'topic_key':req.topic,'focus':req.focus,'public_query':req.public_query if req.topic=='other' else '', 'topic':topic['label'],'questions':topic['questions'],'route':topic['route'],'matches':mixed,'evidence':evidence,'findings':findings,'notice':notice,'providers':status,'queries':queries,'limitations':'Topic-level research only. Full case-specific assessment, current law and precedent validity require advocate verification. No win probability.'}

