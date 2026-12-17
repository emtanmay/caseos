"""In-memory hybrid index over a versioned, public-only collection."""
import gzip
import math, json, re, hashlib
from collections import Counter,defaultdict
from pathlib import Path
from functools import lru_cache
from matching import CONCEPTS
from fastapi import APIRouter
from pydantic import BaseModel, Field

router=APIRouter()
FILE=Path(__file__).with_name('library.json.gz')
STOP=set('the they them their this that with only and are for was were from have had has which what when where some after before can could should would not how his her into also such under case court appeal other who any there about been will you your help please did him then but now our out want get against law indian does issue india'.split())
GROUPS=CONCEPTS+[
 'builder housing apartment flat possession homebuyer developer construction मकान बिल्डर',
 'delayed delay late deadline overdue देरी',
 'cheque cheques dishonour dishonoured bounced bounce drawer चेक',
 'notice demand served notification',
 'bank balance funds insufficient unpaid',
 'speech expression post posted online internet social offensive सोशल',
 'tax income assessment taxpayer assessee taxes',
 'interest delayed refund excess',
 'treatment doctor patient negligence hospital medical इलाज',
 'consumer deficiency complainant service services',
 'warranty defective defects manufacturer manufacturing part parts',
 'insurance insurer policy claim insured repudiation rejected बीमा',
 'damage damaged loss compensation damages',
 'automobile car vehicle mechanic repair service servicing गाड़ी कार gaadi'
]
LEX=defaultdict(set)
for i,g in enumerate(GROUPS):
    for w in g.split():LEX[w].add(i)

def tokens(s):
    return [w for w in re.findall(r'[a-z]{3,}|[\u0900-\u097f]+|\d+[a-z]*',s.lower()) if w not in STOP]

def vector(words):
    return set().union(*(LEX.get(w,()) for w in set(words)))

def chunks(text,size=1000):
    text=' '.join(text.split())
    start=0
    while start<len(text):
        end=min(len(text),start+size)
        if end<len(text):
            cut=text.rfind(' ',start+size//2,end)
            if cut!=-1:end=cut
        if end-start>=45:yield text[start:end]
        if end>=len(text):break
        start=max(start+1,end-120)
        gap=text.find(' ',start,end)
        if gap>=0:start=gap+1

# Additional domain anchors for reviewed seed cases prevent false positives
# such as matching a tenant's deposit to an income tax refund.
ANCHORS={
'ESCR010001932006':'car cars vehicle automobile clutch dealer dealership workshop warranty गाड़ी कार gaadi',
'ESCR010000532006':'tax taxes taxpayer assessee tds आयकर',
'ESCR010000702012':'cheque cheques चेक',
'ESCR010005752012':'cheque cheques चेक',
'ESCR010000942007':'contempt arbitration advance advances',
'ESCR010002342004':'housing allotment builder authority possession आवास',
'ESCR010003661993':'housing allotment builder authority development आवास',
'ESCR010005392015':'speech offensive expression 66a censorship इंटरनेट',
'ESCR010007071995':'hospital medical treatment doctor patient इलाज',
'ESCR010007372019':'apartment builder flat homebuyer developer बिल्डर',
'ESCR010008482023':'insurance insurer policy insured बीमा',
}
class Index:
    def __init__(self,docs):
        self.docs=docs
        self.rows=[]
        self.post=defaultdict(dict)
        self.concepts=defaultdict(set)
        seen=set()
        for d in docs:
            for page in d['pages']:
                for passage in chunks(page['text']):
                    if passage in seen:continue
                    seen.add(passage)
                    idx=len(self.rows)
                    words=tokens(passage)
                    v=vector(words)
                    for w,n in Counter(words).items():self.post[w][idx]=n
                    for k in v:self.concepts[k].add(idx)
                    self.rows.append((d,page['number'],passage,len(words),v))
        self.avg=sum(r[3] for r in self.rows)/max(1,len(self.rows)) or 1
    def search(self,text,limit=5):
        terms=set(tokens(text))
        features=vector(terms)
        scores=Counter()
        hits=defaultdict(set)
        for w in sorted(terms):
            posting=self.post.get(w,{})
            idf=math.log((len(self.rows)+1)/(len(posting)+.5))
            for i,n in posting.items():
                hits[i].add(w)
                scores[i]+=idf*n*2.2/(n+1.2*(.25+.75*self.rows[i][3]/self.avg))
        candidates=set(scores)
        for f in features:candidates.update(self.concepts.get(f,()))
        ranks={}
        for i in candidates:
            d,p,chunk,_,vec=self.rows[i]
            anchor=ANCHORS.get(d['id'])
            if anchor and not terms.intersection(anchor.split()):continue
            overlap=features&vec
            # Suppress generic one-word matches. Require a factual anchor.
            if len(overlap)<2 and (len(hits[i])<2 or not overlap):continue
            if not hits[i] and len(overlap)<3:continue
            sim=len(overlap)/math.sqrt(max(1,len(features)*len(vec)))
            ranks[i]=scores[i]/(scores[i]+7)*.55+sim*.45
        out=[];counts=Counter()
        for i in sorted(ranks,key=lambda i:(-ranks[i],i)):
            d,p,chunk,_,_=self.rows[i]
            if counts[d['id']]>=2:continue
            counts[d['id']]+=1
            out.append(dict(id='L'+str(len(out)+1),case_id=d['id'],title=d['title'],court=d['court'],date=d['date'],pdf_url=d['url'],page=p,text=chunk,attribution=d['credit'],matched=sorted(hits[i])[:8]))
            if len(out)>=limit:break
        return out

@lru_cache(maxsize=1)
def index():
    return Index(json.loads(gzip.decompress(FILE.read_bytes())))

class Query(BaseModel):
    include_archive:bool=False
    text:str=Field(min_length=3,max_length=9000)

@router.get('/api/library')
def stats():
    import archive
    lib=index()
    return dict(directory=archive.stats(),judgments=len(lib.docs),chunks=len(lib.rows),version=hashlib.sha256(FILE.read_bytes()).hexdigest()[:12],courts=sorted({d['court'] for d in lib.docs}))

@router.post('/api/library/search')
async def search(req:Query):
    import archive
    from matching import bounded
    result=dict(**stats(),passages=index().search(req.text))
    if req.include_archive:
        result['archive']=await bounded(archive.retrieve(req.text),16,archive.EMPTY)
    return result

@router.get('/api/library/sample')
async def sample():
    """Fixed smoke test. Expose coverage and IDs only."""
    result=await search(Query(text='My car was damaged after servicing at the dealership. The workshop refused warranty repairs.',include_archive=True))
    report=result['archive']
    return dict(state=report['state'],rows=report['rows'],checked=report['checked'],requested=report['requested'],
                local=len(result['passages']),records=[p['case_id'] for p in report['passages']])
