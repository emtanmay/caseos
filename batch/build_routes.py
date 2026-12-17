"""Join verified topic masks to the exact compressed page boundaries."""
import collections, gzip, json, struct, sys
from pathlib import Path
from process import COUNTS, REV, LABELS
from verify import check

def build(root, directory):
    report=check(root)
    result=[]
    for court,splits in COUNTS.items():
        for split,total in splits.items():
            pages=[]
            for f in directory.glob(f'{court}-{split}-*.blocks'):
                obj=json.loads(f.read_text())
                if (obj['revision'],obj['court'],obj['split'])!=(REV,court,split):
                    raise ValueError('Incorrect page source')
                pages.extend(obj['blocks'])
            data=gzip.decompress((root/f'{court}-{split}-0-{total}'/'topics.u64.gz').read_bytes())
            expected=0
            for start,n,where,size,sha in sorted(pages):
                if start!=expected or n<=0:raise ValueError('Invalid page interval')
                expected+=n
                masks=collections.Counter(struct.iter_unpack('<Q',data[start*8:expected*8]))
                freq=[0]*len(LABELS)
                for (mask,),count in masks.items():
                    while mask:
                        flag=mask&-mask
                        freq[flag.bit_length()-1]+=count
                        mask-=flag
                result.append([court,split,start,n,where,size,sha,freq])
            if expected!=total:raise ValueError('Incomplete coverage')
    for i,k in enumerate(LABELS):
        if sum(b[-1][i] for b in result)!=report['topic_frequency'][k]:
            raise ValueError('Topic frequency mismatch')
    return dict(revision=REV,labels=LABELS,rows=report['rows'],tagged=report['matched'],blocks=result)

if __name__=='__main__':
    obj=build(Path(sys.argv[1]),Path(sys.argv[2]))
    print(len(obj['blocks']),obj['rows'],obj['tagged'])
    Path(sys.argv[3]).write_bytes(gzip.compress(json.dumps(obj,separators=(',',':')).encode(),mtime=0))
