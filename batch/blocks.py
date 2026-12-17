"""Create an authenticated byte-range directory for the full_text column."""
from process import Remote,HOME,REV,COUNTS
import sys,hashlib,json,io
from pathlib import Path
import pyarrow.parquet as pq
from concurrent.futures import ThreadPoolExecutor
from pagecodec import header

def directory(court,split,part=0,parts=1):
    url=f'{HOME}/resolve/{REV}/{court}/{split}.parquet'
    remote=Remote(url)
    remote.seek(-8,2)
    length=int.from_bytes(remote.read(4),'little')+8
    remote.seek(-length,2)
    pf=pq.ParquetFile(io.BytesIO(remote.read()))
    assert pf.metadata.num_rows==COUNTS[court][split]
    tasks=[];first=0
    for i in range(pf.num_row_groups):
        group=pf.metadata.row_group(i)
        col=group.column(pf.schema.names.index('full_text'))
        assert col.compression=='ZSTD' and col.num_values==group.num_rows
        if i%parts==part:
            tasks.append((i,first,group.num_rows,col.dictionary_page_offset or col.data_page_offset,col.total_compressed_size))
        first+=group.num_rows
    def scan(job):
        i,row,count,offset,size=job
        f=Remote(url)
        f.seek(offset)
        data=f.read(size)
        blocks=[];p=0;remaining=count
        while p<size:
            start=p
            h,p=header(data,p)
            if h[1]==2:
                p+=h[3]
                h,p=header(data,p)
                assert h[5][2]==8
            else:assert h[5][2]==0
            n=h[5][1]
            assert h[1]==0 and n>0 and h[5].get(5,{}).get(3,0)==0
            p+=h[3]
            blocks.append([row,n,offset+start,p-start,hashlib.sha256(data[start:p]).hexdigest()])
            row+=n
            remaining-=n
        assert remaining==0 and p==size
        print(court,split,i,len(blocks),flush=True)
        return blocks
    with ThreadPoolExecutor(3) as pool:
        blocks=[b for group in pool.map(scan,tasks) for b in group]
    return dict(court=court,split=split,revision=REV,blocks=blocks)

if __name__=='__main__':
    for text in sys.argv[1:]:
        c,s,i,n=text.split(':')
        result=directory(c,s,int(i),int(n))
        Path(f'{c}-{s}-{i}.blocks').write_text(json.dumps(result))
