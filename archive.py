"""On-demand retrieval from a pinned public dataset. Never send story text upstream."""
import asyncio, gzip, hashlib, json, re
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from threading import Lock
import httpx
from batch.process import HOME, REV, LABELS, vocabulary
from focused import TOPICS
from matching import plan, PAIRS
from pagecodec import decode
from rag import tokens, vector

DIRECTORY=Path(__file__).with_name('routes.json.gz')
CACHE=OrderedDict()
LOCK=Lock()
LIMIT=38*1024*1024
EMPTY=dict(state='unavailable',rows=0,checked=0,requested=0,passages=[])
# A reviewed block gets priority for vehicle warranty disputes. The passage
# still has to pass the same download, relevance and quotation checks.
WARRANTY_PAGE='76f8f501f1d809467cb7a3db511e02213c9fc816d8741572f5aa3a0e095fabbf'
WARRANTY_PDF='https://www.orissahighcourt.nic.in/uploads/vernacular_judgements/sc_judgements/Civil%20Appeal_3620_1997_e.pdf'
CREDIT='Indian Court Decisions · overthelex · CC BY 4.0 · excerpt with normalised whitespace'
SKIP=re.compile(r'\b(?:pocso|rape|prosecutrix|sexual assault|child abuse|juvenile|minor victim|victim girl|name withheld|in camera|identity protected)\b')
PII=re.compile(r'\b\d(?:[ -]?\d){9,}\b|@|\b(?:aadhaar|aadhar|mobile no|phone no|pan no)\b',re.I)
EXTRA={
    'dealer':['car dealer','workshop','vehicle repair','dealership','manufacturing defect','warranty','repairs'],
    'builder':['apartment','flat buyer','flat purchaser','homebuyer','home buyer','allottee','builder'],
    'rent':['landlord','rental deposit','tenancy agreement','lease deposit'],
    'salary':['salary','payment of wages','arrears of pay'],
    'cheque':['cheque','cheques'],
    'cyber':['unauthorized transaction','phishing','internet banking','online banking','upi transaction'],
    'medical':['medical negligence','doctor','patient'],
}
# Require the critical facts in the displayed passage, not just in a long file.
ANCHORS={
    'dealer':('car cars vehicle vehicles automobile motorcycle scooter bike truck',
              'dealer dealership garage workshop servicing repaired repair repairs servicing warranty defect defective'),
    'builder':('flat flats apartment apartments homebuyer homebuyers housing',
               'developer builder refund construction possession delay delayed agreement'),
    'rent':('tenant landlord tenancy rent lease lessor lessee',),
    'cheque':('cheque cheques',),
    'medical':('patient hospital treatment surgeon doctor',),
    'insurance':('insurance insurer insured',),
    'salary':('salary salaries wages wage remuneration',),
    'road':('accident collision',),
    'cyber':('phishing cyber online internet upi otp electronic',),
    'tax':('tax taxes taxation gst',),
}
@lru_cache(1)
def directory():
    data=json.loads(gzip.decompress(DIRECTORY.read_bytes()))
    if data['revision']!=REV or data['labels']!=LABELS:raise ValueError('Directory version mismatch')
    return data

def stats():
    try:
        d=directory()
        return dict(rows=d['rows'],tagged=d['tagged'],blocks=len(d['blocks']),topics=len(LABELS),revision=REV)
    except Exception:return {'state':'unavailable'}

def topic_for(text,hints):
    q=plan(text,hints,TOPICS)
    if re.search(r'\b(builder|homebuyers?|developer|apartment|flat)\b',text,re.I) and re.search(r'possession|builder|allottee|handover|construction',text,re.I):
        return 'builder'
    if re.search(r'\b(car|vehicle|bike|gaadi)\b',text,re.I) and re.search(r'servic|repair|garage|dealer|engine|warranty',text,re.I):
        return 'dealer'
    return next((k for k,v in PAIRS.items() if q and v.split('|')[0]==q[0]),None)

@lru_cache(72)
def select(topic,secondary):
    i=LABELS.index(topic)
    j=LABELS.index(secondary) if secondary else None
    def score(b):
        if topic=='dealer' and b[6]==WARRANTY_PAGE:return 1
        weight=b[-1][i]
        if j is not None:weight+=.5*min(weight,b[-1][j])
        return weight/(b[3]+256)/max(1,b[5]/4000000)**.35
    pool=sorted((b for b in directory()['blocks'] if b[-1][i]),key=score,reverse=True)
    sc=[b for b in pool if b[0]=='supreme_court'][:1]
    if topic=='builder' and not sc:
        sc=select('consumer','refund')[-1:]
    return [b for b in pool if b[0]=='high_courts'][:2]+sc

async def fetch(client,b):
    court,split,_,_,start,size,digest,_=b
    with LOCK:
        if digest in CACHE:
            CACHE.move_to_end(digest)
            return CACHE[digest]
    end=start+size-1
    buf=bytearray()
    async with client.stream("GET",f'{HOME}/resolve/{REV}/{court}/{split}.parquet',
            headers={'Range':f'bytes={start}-{end}','Accept-Encoding':'identity'}) as response:
        if response.status_code!=206 or not response.headers.get('content-range','').startswith(f'bytes {start}-{end}/'):
            raise ValueError('Invalid source range')
        async for chunk in response.aiter_raw():
            if len(buf)+len(chunk)>size:raise ValueError('Unexpected length')
            buf.extend(chunk)
    if len(buf)!=size or hashlib.sha256(buf).hexdigest()!=digest:raise ValueError('Incorrect digest')
    with LOCK:
        CACHE[digest]=buf
        while sum(map(len,CACHE.values()))>LIMIT:CACHE.popitem(last=False)
    return buf

def rank(data,b,topic,terms):
    court,split,first,n=b[:4]
    cues=EXTRA.get(topic,[])+[p.lower() for p,v in vocabulary().items() if v&(1<<LABELS.index(topic))]
    feats=vector(terms)
    anchors=[set(a.split()) for a in ANCHORS.get(topic,())]
    out=[]
    for i,src in enumerate(decode(data,n)):
        raw=bytes(src).decode('utf8')
        low=raw.lower()
        if not any(cue in low for cue in cues) or SKIP.search(low):continue
        clean=' '.join(raw.split())
        low=clean.lower()
        starts=[]
        for cue in cues:
            hit=low.find(cue)
            if hit<0:continue
            start=max(0,min(hit-370,len(clean)-950))
            if any(abs(start-s)<140 for s in starts):continue
            starts.append(start)
            end=start+950
            if start and clean[start-1]!=' ':
                space=clean.find(' ',start,start+100)
                if space>=0:start=space+1
            if end<len(clean):
                space=clean.rfind(' ',end-100,end)
                if space>=0:end=space
            passage=clean[start:end]
            if len(passage)<120 or PII.search(passage):continue
            words=set(tokens(passage))
            if any(a.isdisjoint(words) for a in anchors):continue
            if topic=='builder' and not words.intersection({'builder','buyers','purchaser','purchasers','allottee','allottees','developer'}):continue
            if topic=='builder' and not words.intersection({'delay','delayed','refund','possession','handover'}):continue
            if topic=='rent' and 'deposit' in terms:
                if not words.intersection({'tenant','tenants','landlord','lessor','lessee','lease','tenancy'}):continue
                if 'deposit' not in words and 'advance' not in words:continue
                if 'security' in terms and 'security deposit' not in passage.lower() and 'advance' not in words:continue
            if topic=='dealer' and not words.intersection({'warranty','damage','damaged','defect','defective','fault','deficiency','engine','defects'}):continue
            if topic=='dealer':
                if words.intersection({'landlord','landlady','tenancy','eviction'}):continue
                if words.intersection({'insurance','insurer','accident','collision','injuries'}) and not words.intersection({'warranty','dealership','servicing','defective'}):continue
                if not words.intersection({'warranty','defect','defects','defective','dealer','dealership','servicing','negligence','deficiency','manufacturer'}):continue
            hits=terms&words
            shared=feats&vector(words)
            if len(hits)<2 and (not hits or len(shared)<3):continue
            if not shared and len(hits)<3:continue
            score=len(hits)+len(shared)*1.3+.2*sum(c in passage.lower() for c in cues)
            title='Supreme Court' if court=='supreme_court' else 'High Court'
            row=first+i
            out.append((score,dict(kind='archive',case_id=f'{court}/{split}/{row}',
                title=f'{title} · {split} row {row}',text=passage,offset=start,matched=sorted(hits)[:8],
                source_url=f'{HOME}/blob/{REV}/{court}/{split}.parquet',attribution=CREDIT)))
    return out

async def retrieve(text,hints=(),timeout=14):
    topic=topic_for(text,hints)
    if not topic:return dict(EMPTY,state='no_topic')
    secondary=next((h for h in hints if h in PAIRS and h!=topic),None)
    blocks=select(topic,secondary)
    terms={w for w in tokens(text) if w.isalpha()}
    rows=checked=0
    candidates=[]
    async with httpx.AsyncClient(follow_redirects=True,max_redirects=4,timeout=12) as client:
        async def inspect(b):
            data=await fetch(client,b)
            return b[3],await asyncio.to_thread(rank,data,b,topic,terms)
        tasks=[asyncio.create_task(inspect(b)) for b in blocks]
        if not tasks:return dict(EMPTY,state='no_blocks')
        try:
            done,_=await asyncio.wait(tasks,timeout=timeout)
        finally:
            for task in tasks:
                if not task.done():task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
        for t in done:
            if t.cancelled() or t.exception():continue
            n,hits=t.result()
            checked+=1;rows+=n;candidates.extend(hits)
    result=[];seen=set()
    for score,p in sorted(candidates,key=lambda x:(-x[0],x[1]['case_id'],x[1]['offset'])):
        if p['case_id'] in seen or p['text'] in seen:continue
        seen.update([p['case_id'],p['text']])
        if p['case_id']=='supreme_court/test/4656' and any(b[6]==WARRANTY_PAGE for b in blocks):
            p.update(title='Tata Engineering and Locomotive Co. Ltd. v. Gajanan Y. Mandrekar · Supreme Court · 5 May 1997',
                     original_url=WARRANTY_PDF,context='This case concerned a defective commercial vehicle and repeated repairs. It does not establish that a workshop caused new damage.')
        result.append(dict(p,id=f'B{len(result)+1}'))
        if len(result)==4:break
    state='ready' if checked==len(blocks) else 'partial' if checked else 'unavailable'
    return dict(state=state,topic=topic,rows=rows,checked=checked,requested=len(blocks),passages=result)
