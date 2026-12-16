import re
from fastapi import HTTPException

COURTS={"SCIN01":"Supreme Court","APHC01":"Andhra Pradesh","BRHC01":"Patna","CGHC01":"Chhattisgarh","DLHC01":"Delhi","GAHC01":"Gauhati","GJHC01":"Gujarat","HCBM01":"Bombay","HCMA01":"Madras","HPHC01":"Himachal Pradesh","JHHC01":"Jharkhand","JKHC01":"Jammu and Kashmir","KAHC01":"Karnataka","KLHC01":"Kerala","MLHC01":"Meghalaya","MNHC01":"Manipur","MPHC01":"Madhya Pradesh","ODHC01":"Orissa","RJHC01":"Rajasthan","SKHC01":"Sikkim","TRHC01":"Tripura","TSHC01":"Telangana","UKHC01":"Uttarakhand","UPHC01":"Allahabad","WBCH01":"Calcutta","PHHC01":"Punjab and Haryana"}
ACTS='bns bnss bsa ipc crpc iea constitution'.split()

def refs(values):
    if not isinstance(values,list):return []
    return list(dict.fromkeys(x.lower().strip() for x in values if isinstance(x,str) and re.fullmatch(r'('+'|'.join(ACTS)+r') [1-9][0-9]{0,2}[a-z]{0,3}',x.strip(),re.I)))[:6]

async def provision(ref):
    from app import fetch, BASE
    act,number=ref.split()
    path=f"/acts/{act}/{'articles' if act=='constitution' else 'sections'}/{number.upper()}"
    try:
        d=await fetch(path)
    except HTTPException:return None
    if not isinstance(d,dict) or str(d.get('number')).lower()!=number or str(d.get('act')).split('-')[0]!=act or d.get('status')=='omitted' or not isinstance(d.get('text'),str) or not d['text'].strip():return None
    return dict(ref=ref,heading=d.get('heading'),status=d.get('status'),text=d['text'][:5000],url=BASE+path)

def checked(items,laws):
    out=[]
    for item in items if isinstance(items,list) else []:
        if not isinstance(item,dict) or not isinstance(item.get('ref'),str):continue
        law=laws.get(item['ref'])
        if not law or not all(isinstance(item.get(k),str) and item[k].strip() for k in ('quote','test','response')):continue
        quote=' '.join(item['quote'].split())
        if 25<=len(quote)<=600 and quote in ' '.join(law['text'].split()):
            out.append(dict(**law,quote=quote,test=item['test'][:800],response=item['response'][:800]))
    return out[:6]
