from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pathlib import Path
import httpx, re
from collections import Counter
app=FastAPI(title='CaseOS',version='0.1')
BASE='https://api.kanoon.dev/v1'
async def fetch(path,params=None):
    try:
        async with httpx.AsyncClient(timeout=35) as c:
            r=await c.get(BASE+path,params=params)
        if r.status_code==202: return {'status':'processing','retry_after':r.headers.get('Retry-After','5')}
        if r.status_code!=200: raise HTTPException(r.status_code, f'Judgment provider returned {r.status_code}. Check original source or retry later.')
        return r.json()
    except (httpx.HTTPError,ValueError): raise HTTPException(503,'Judgment provider unavailable. No substitute cases have been generated.')
@app.get('/')
def home(): return FileResponse(Path(__file__).with_name('index.html'))
@app.get('/api/health')
def health(): return {'status':'ok','provider':'Kanoon.dev','live_connection_verified':False}
@app.get('/api/search')
async def search(q:str=Query(min_length=2,max_length=300),court:str=''):
    if court not in ('','SCIN01','GJHC01'): raise HTTPException(400,'Unsupported court')
    p={'q':q,'limit':12}
    if court:p['court']=court
    return await fetch('/judgments/search',p)
@app.get('/api/case/{case_id}')
async def case(case_id:str,q:str=''):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,120}',case_id):raise HTTPException(400,'Invalid case identifier')
    meta=await fetch('/judgments/'+case_id)
    try: body=await fetch('/judgments/'+case_id+'/text')
    except HTTPException as e: return {'meta':meta,'status':'unavailable','notice':e.detail,'passages':[]}
    if body.get('status')=='processing':return {'meta':meta,**body,'passages':[]}
    return {'meta':meta,'status':'ready','pages':body.get('pages',[]),'passages':extract(body.get('pages',[]),q),'notice':'Extractive candidates, not verified holdings. Read full judgment and check current law.'}
def extract(pages,q):
    terms=set(re.findall(r'\b[a-z]{3,}\b',q.lower()))-set('the and for with was were has have from that this'.split())
    out=[]
    patterns={'Possible reasoning':r'\b(we find|we hold|in our view|we are of the opinion|we conclude|therefore|accordingly|because|in view of)\b','Possible disposition':r'\b(appeal is|petition is|application is|suit is|dismissed|allowed|set aside|remanded)\b','Possible evidence discussion':r'\b(evidence|document|burden of proof|agreement|testimony|record)\b'}
    for page in pages:
        s=' '.join(str(page.get('text','')).split())
        for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])',s):
            if len(sentence)<45:continue
            hits=terms & set(re.findall(r'\b[a-z]{3,}\b',sentence.lower()))
            for label,pat in patterns.items():
                if re.search(pat,sentence,re.I):
                    out.append({'page':page.get('number'),'text':sentence[:1200],'kind':label,'matched_terms':sorted(hits),'rank':len(hits)});break
    out.sort(key=lambda x:x['rank'],reverse=True)
    return [x for label in patterns for x in [a for a in out if a['kind']==label][:4]]
