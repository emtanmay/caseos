"""Locate an indexed row for private review. Full text stays off stdout by default."""
import argparse, gzip, hashlib, io, json, struct
from pathlib import Path
import pyarrow.parquet as pq
from process import HOME, REV, LABELS, WIDTH, COUNTS, Remote, fetch

def locate(folder, row, source=None):
    info=json.loads((folder/'manifest.json').read_text())
    court,split=info['court'],info['split']
    n=COUNTS[court][split]
    expected=f'{HOME}/resolve/{REV}/{court}/{split}.parquet'
    if info['source']!=expected or info['revision']!=REV or info['labels']!=LABELS:
        raise ValueError('Index source or label mismatch')
    if not info['first_row']<=row<info['stop_exclusive']<=n:raise IndexError('Row outside this partition')
    blob=(folder/'topics.u64.gz').read_bytes()
    if hashlib.sha256(blob).hexdigest()!=info['sha256']:raise ValueError('Index checksum failed')
    mask=struct.unpack_from('<Q',gzip.decompress(blob),(row-info['first_row'])*WIDTH)[0]
    if source is None:source=Remote(expected)
    reader=pq.ParquetFile(source,pre_buffer=False)
    if reader.metadata.num_rows!=n:raise ValueError('Unexpected source length')
    left=row
    for group in range(reader.num_row_groups):
        count=reader.metadata.row_group(group).num_rows
        if left>=count:
            left-=count
            continue
        for batch in reader.iter_batches(batch_size=256,row_groups=[group],use_threads=False):
            if left<batch.num_rows:
                selected=batch.slice(left,1).to_pylist()[0]
                return dict(row=row,source=expected,labels=[label for i,label in enumerate(LABELS) if mask&(1<<i)],
                            attribution=info['attribution'],record=selected)
            left-=batch.num_rows
    raise ValueError('Could not read selected row')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('row',type=int)
    p.add_argument('--local-parquet',type=Path)
    p.add_argument('--private-output',type=Path)
    a=p.parse_args()
    result=locate(a.folder,a.row,a.local_parquet)
    if a.private_output:
        with a.private_output.open('x') as dest:
            json.dump(result,dest,default=str,ensure_ascii=False)
    print('Source row',a.row,'labels',result['labels'],'text characters',len(result['record']['full_text'] or ''))
