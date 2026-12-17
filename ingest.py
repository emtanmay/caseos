"""Run python ingest.py feed.json to merge reviewed public Kanoon.dev records."""
from pathlib import Path
import gzip
import json,re,sys
from urllib.parse import urlparse
from rag import FILE,Index

def prepare(m,pages):
    src=m['source']
    url=urlparse(src['pdf_url'])
    if src['license']!='CC-BY-4.0' or url.scheme!='https' or url.hostname not in {'indian-supreme-court-judgments.s3.amazonaws.com','indian-high-court-judgments.s3.amazonaws.com'} or m.get('withheld'):
        raise ValueError('Check redistribution and source')
    if not re.fullmatch('[A-Za-z0-9_-]{1,120}',m['id']):raise ValueError('Invalid ID')
    rows=[]
    for page in pages:
        if not isinstance(page.get('text'),str) or not page['text'].strip():continue
        number=int(page['number'])
        if number<1:raise ValueError('Invalid page')
        rows.append(dict(number=number,text=' '.join(page['text'].split())))
    if not rows:raise ValueError('No readable pages')
    return dict(id=m['id'],title=m['title'],court=m['court']['name'],date=m['decision_date'],url=src['pdf_url'],credit=src['attribution']+' '+src['license_url']+' Extracted via Kanoon.dev, whitespace normalized and passages split.',pages=rows)

def merge(feed,path=FILE):
    docs={d['id']:d for d in json.loads(gzip.decompress(path.read_bytes()))} if path.exists() else {}
    for r in feed:
        d=prepare(r['meta'],r['pages'])
        docs[d['id']]=d
    items=sorted(docs.values(),key=lambda d:d['id'])
    idx=Index(items)
    if not idx.rows:raise ValueError('Empty index')
    tmp=path.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(json.dumps(items,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
    tmp.replace(path)
    print(len(items),'judgments',len(idx.rows),'chunks')
if __name__=='__main__':merge(json.loads(Path(sys.argv[1]).read_text()))
