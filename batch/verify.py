"""Verify and query the CaseOS public batch artifacts, without loading the raw texts."""
import argparse, collections, gzip, hashlib, json, struct, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process import COUNTS, REV, WIDTH, LABELS, vocabulary, HOME

def check(root,required=(),limit=10,partial=False):
    records=[]
    seen=set()
    topics=collections.Counter()
    hits=[]
    total_hits=0
    target=sum(1<<LABELS.index(label) for label in set(required))
    for file in sorted(root.glob('*/manifest.json')):
        m=json.loads(file.read_text())
        court,split=m['court'],m['split']
        if (court,split) in seen:raise ValueError('Duplicate partition')
        seen.add((court,split))
        n=COUNTS[court][split]
        if (m['first_row'],m['stop_exclusive'],m['rows'])!=(0,n,n):raise ValueError('Row interval mismatch')
        if not (0<=m['matched']<=m['readable']<=n):raise ValueError('Count mismatch')
        if m['revision']!=REV or m['source']!=f'{HOME}/resolve/{REV}/{court}/{split}.parquet':raise ValueError('Wrong dataset')
        digest=hashlib.sha256(json.dumps(vocabulary(),sort_keys=True).encode()).hexdigest()
        if m['labels']!=LABELS or m['pattern_digest']!=digest:raise ValueError('Wrong vocabulary')
        blob=(file.parent/'topics.u64.gz').read_bytes()
        if hashlib.sha256(blob).hexdigest()!=m['sha256']:raise ValueError('Checksum mismatch')
        data=gzip.decompress(blob)
        if len(data)!=WIDTH*n:raise ValueError('Bad record length')
        counts=collections.Counter()
        matched=0
        for index,(mask,) in enumerate(struct.iter_unpack('<Q',data)):
            if not mask:continue
            matched+=1
            if target and mask&target==target:
                total_hits+=1
                if len(hits)<limit:hits.append([court,split,index])
            while mask:
                low=mask&-mask
                counts[LABELS[low.bit_length()-1]]+=1
                mask-=low
        if m['matched']!=matched or any(counts[k]!=m['topics'][k] for k in LABELS):
            raise ValueError('Topic counts disagree')
        topics.update(counts)
        records.append({k:m[k] for k in ['court','split','rows','readable','matched','sha256']})
    missing=sorted({(k,s) for k in COUNTS for s in COUNTS[k]}-seen)
    if missing and not partial:raise ValueError('Missing partitions '+str(missing))
    report=dict(revision=REV,partitions=records,missing=missing,topic_frequency=topics)
    for k in ['rows','readable','matched']:report[k]=sum(m[k] for m in records)
    if required:report.update(filters=required,matching_rows=total_hits,first_matches=hits)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('--topics',nargs='+',choices=LABELS,default=[])
    p.add_argument('--allow-partial',action='store_true')
    args=p.parse_args()
    print(json.dumps(check(args.directory,args.topics,partial=args.allow_partial),indent=2))
