"""CaseOS batch indexing. Inputs are pinned public data, outputs contain no text."""
import argparse, array, collections, gzip, hashlib, io, json, os, re, struct, sys, time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from matching import PAIRS
REV='30e604222ae94c9881dd42626b2cd07294cf1e56'
HOME='https://huggingface.co/datasets/overthelex/indian-court-decisions'
COUNTS={'supreme_court':{'test':5019,'validation':4990,'train':40044},
        'high_courts':{'test':1457934,'validation':1459319,'train':11682776}}
EXTRA={'dealer':'car warranty|vehicle manufacturer|manufacturing defect',
       'cyber':'information technology act|online fraud|computer resource',
       'tax':'income tax|income-tax|goods and services tax|central excise|taxable income',
       'cheque':'dishonour of cheque|dishonor of cheque|dishonour of the cheque',
       'insurance':'insurance company|insurance policy|repudiation of claim',
       'medical':'medical treatment|medical malpractice',
       'criminal':'penal code|criminal appeal|criminal procedure',
       'builder':'delay in possession|apartment buyer|flat purchaser',
       'consumer':'consumer dispute|consumer forum',
       'salary':'arrears of salary|payment of wages',
       'rent':'rent control|rent agreement'}
LABELS=list(PAIRS)
WIDTH=8
assert len(LABELS)<=WIDTH*8
def vocabulary():
    terms=collections.defaultdict(int)
    for i,tag in enumerate(LABELS):
        for word in (PAIRS[tag]+'|'+EXTRA.get(tag,'')).split('|'):
            if word:terms[word]|=1<<i
    return dict(terms)

def matcher():
    import ahocorasick
    model=ahocorasick.Automaton()
    for k,v in vocabulary().items():model.add_word(k,(len(k),v))
    model.make_automaton()
    def score(text):
        mask=0
        for end,(length,value) in model.iter(text):
            if end+1>length and text[end-length].isalnum():continue
            if end+1<len(text) and text[end+1].isalnum():continue
            mask|=value
        return mask
    return score

def fetch(url,start=None,end=None):
    headers={'User-Agent':'caseos-batch/1','Accept-Encoding':'identity'}
    if start is not None:headers['Range']=f'bytes={start}-{end}'
    for attempt in range(4):
        try:
            with urlopen(Request(url,headers=headers),timeout=120) as r:
                if start is None:
                    if r.status!=200:raise ValueError('Expected full response')
                    return r.read()
                match=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''))
                if r.status!=206 or not match:raise ValueError('Server did not honour byte range')
                a,b,n=map(int,match.groups())
                data=r.read()
                if a!=start or b!=min(n-1,end) or len(data)!=b-a+1:raise IOError('Incorrect range')
                return data,n
        except HTTPError as e:
            if e.code not in (408,429,500,502,503,504) or attempt==3:
                raise RuntimeError('Dataset returned HTTP '+str(e.code)) from None
            time.sleep(min(120,int(e.headers.get('Retry-After','10'))) if e.code==429 else 3**attempt)
        except (URLError,OSError,EOFError):
            if attempt==3:raise RuntimeError('Dataset network failure') from None
            time.sleep(3**attempt)

class Remote(io.RawIOBase):
    """Bounded range reads for Parquet row groups larger than local disk."""
    def __init__(self,url):
        self.url=url
        self.pos=0
        self.cache=collections.OrderedDict()
        _,self.length=fetch(url,0,0)
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,n,whence=0):
        value=[0,self.pos,self.length][whence]+n
        if value<0:raise ValueError('Negative offset')
        self.pos=value
        return value
    def read(self,n=-1):
        block=32*1024**2
        end=self.length if n<0 else min(self.length,self.pos+n)
        buf=io.BytesIO()
        while self.pos<end:
            i=self.pos//block*block
            if i not in self.cache:
                self.cache[i]=fetch(self.url,i,min(i+block,self.length)-1)[0]
                if len(self.cache)>3:self.cache.popitem(last=False)
            self.cache.move_to_end(i)
            b=min(end,i+block)
            buf.write(self.cache[i][self.pos-i:b-i])
            self.pos=b
        return buf.getvalue()

def process(court,split,out,start=0,stop=None,source=None):
    import pyarrow.parquet as pq
    url=f'{HOME}/resolve/{REV}/{court}/{split}.parquet'
    if source is None:
        source=io.BytesIO(fetch(url)) if court=='supreme_court' else Remote(url)
    pf=pq.ParquetFile(source,pre_buffer=False)
    total=pf.metadata.num_rows
    if total!=COUNTS[court][split]:raise ValueError(f'Expected {COUNTS[court][split]}, found {total}')
    stop=min(stop or total,total)
    if start<0 or stop<=start:raise ValueError('Invalid batch interval')
    run=out/f'{court}-{split}-{start}-{stop}'
    run.mkdir(exist_ok=True,parents=True)
    classify=matcher()
    meta=dict(source=url,attribution='Derived topic flags from overthelex/indian-court-decisions (CC BY 4.0) https://creativecommons.org/licenses/by/4.0/',revision=REV,
              court=court,split=split,first_row=start,stop_exclusive=stop,rows=0,readable=0,matched=0,
              labels=LABELS,topics=dict.fromkeys(LABELS,0),pattern_digest=hashlib.sha256(json.dumps(vocabulary(),sort_keys=True).encode()).hexdigest(),
              format='Little-endian uint64 per source row. Bit i = labels[i] matched. No legal findings.')
    final=run/'topics.u64.gz'
    tmp=run/'partial.gz'
    offset=0
    with gzip.open(tmp,'wb',compresslevel=3) as f:
        for group in range(pf.num_row_groups):
            count=pf.metadata.row_group(group).num_rows
            if offset>=stop:break
            if offset+count<=start:
                offset+=count
                continue
            for batch in pf.iter_batches(batch_size=512,row_groups=[group],columns=['full_text'],use_threads=False):
                size=batch.num_rows
                raw=bytearray()
                if offset+size>start:
                    for text in batch.column(0).slice(max(0,start-offset),min(size,stop-offset)-max(0,start-offset)).to_pylist():
                        value=' '.join((text or '').lower().split())
                        bits=classify(value)
                        raw.extend(struct.pack('<Q',bits))
                        meta['rows']+=1
                        meta['readable']+=bool(value)
                        meta['matched']+=bool(bits)
                        while bits:
                            low=bits&-bits
                            meta['topics'][LABELS[low.bit_length()-1]]+=1
                            bits-=low
                f.write(raw)
                offset+=size
                if offset>=stop:break
            print('Rows indexed',meta['rows'],'of',stop-start,flush=True)
    if meta['rows']!=stop-start or meta['readable']==0:raise ValueError('Incomplete batch')
    if len(gzip.decompress(tmp.read_bytes()))!=WIDTH*meta['rows']:raise ValueError('Invalid index')
    tmp.replace(final)
    meta['sha256']=hashlib.sha256(final.read_bytes()).hexdigest()
    (run/'manifest.json').write_text(json.dumps(meta,indent=2))
    print('CASEOS_RESULT',json.dumps({k:meta[k] for k in ['court','split','first_row','stop_exclusive','rows','readable','matched','sha256']}),flush=True)
    return meta

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('court',choices=COUNTS)
    parser.add_argument('split',choices=COUNTS['supreme_court'])
    parser.add_argument('--start',type=int,default=0)
    parser.add_argument('--stop',type=int)
    parser.add_argument('--out',type=Path,default=Path('out'))
    args=parser.parse_args()
    process(**vars(args))
