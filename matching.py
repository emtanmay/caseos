"""Only fixed vocabulary phrases can leave automatic matching for case search."""
import re, asyncio
from collections import Counter

PAIRS = {
'dealer':'vehicle repair|car dealer|deficiency in service',
'rent':'security deposit|landlord tenant|rent refund',
'salary':'unpaid wages|salary arrears|employment termination',
'consumer':'defective goods|consumer complaint|deficiency in service',
'loan':'loan recovery|debt repayment|money lending',
'property':'property title|partition suit|adverse possession',
'family':'maintenance matrimonial|family court|divorce',
'criminal':'criminal complaint|quashing FIR|anticipatory bail',
'contract':'breach of contract|specific performance|contract damages',
'cyber':'cyber fraud|unauthorised transaction|bank liability',
'cheque':'cheque dishonour|legally enforceable debt|dishonour notice',
'road':'motor accident|negligent driving|accident compensation',
'civic':'municipal notice|administrative action|natural justice',
'builder':'delayed possession|builder refund|homebuyer',
'insurance':'insurance repudiation|insurance claim|policy exclusion',
'medical':'medical negligence|hospital negligence|informed consent',
'custody':'child custody|welfare of child|visitation rights',
'traffic':'traffic challan|motor vehicles|driving licence',
'fraud':'cheating|dishonest intention|criminal breach of trust',
'eviction':'eviction tenant|arrears of rent|tenancy',
'workplace':'workplace harassment|sexual harassment|internal committee',
'violence':'domestic violence|protection order|shared household',
'defamation':'defamation|reputation|publication',
'inheritance':'succession|probate|validity of will',
'tax':'tax demand|assessment order|show cause notice',
'privacy':'right to privacy|personal data|privacy violation',
'education':'student admission|university examination|education eligibility',
'trademark':'trademark infringement|passing off|trade mark',
'copyright':'copyright infringement|copyright ownership|copyright',
'termination':'wrongful termination|illegal dismissal|reinstatement',
'police':'illegal detention|unlawful arrest|police misconduct',
'assault':'voluntarily causing hurt|assault|private defence',
'theft':'theft|stolen property|dishonest removal',
'bail':'regular bail|grant of bail|custodial interrogation',
'divorce':'divorce cruelty|matrimonial cruelty|desertion',
'refund':'refund|compensation|consumer protection',
}
EXTRA={'dealer':'garage clutch mechanic workshop dealership servicing engine','rent':'landlord tenant kiraaya deposit','cyber':'upi phishing otp','termination':'fired sacked dismissed','custody':'custody','medical':'doctor surgeon hospital','education':'college university','salary':'salary wages paycheck','traffic':'challan','fraud':'cheated scam','eviction':'evict eviction','road':'accident collision','theft':'stole stolen','violence':'domestic violence'}
def plan(text, hints,topics):
    s=' '+re.sub(r'[^\w]+',' ',text.lower())+' '
    scores=Counter()
    for k in PAIRS:
        terms=set(topics.get(k,{}).get('terms',[])+EXTRA.get(k,'').split()+[k])
        scores[k]=sum(1 for t in terms if ' '+t.lower()+' ' in s)
    if re.search(r'\b(car|vehicle|bike|gaadi)\b',s) and re.search(r'repair|servic|workshop|dealer|engine',s):scores['dealer']+=6
    ids=[k for k in hints if isinstance(k,str) and k in PAIRS]
    ranked=[k for k,n in scores.most_common() if n]
    if not ids and not ranked:return []
    first=ids[0] if ids else ranked[0]
    other=next((k for k in ranked+ids if k!=first),None)
    a,b,c=PAIRS[first].split('|')
    return [a,b,PAIRS[other].split('|')[0] if other and (scores[other]>=2 or other in ids[1:]) else c]

def fuse(groups):
    score=Counter()
    for group in groups:
        for n,m in enumerate(group):
            score[m['id']]+=1/(15+n)
    return score

async def bounded(task,seconds,default):
    try:return await asyncio.wait_for(task,seconds)
    except Exception:return default

# Compare factual concepts locally. Private words are never search parameters.
CONCEPTS = [
 'vehicle car automobile motor bike scooter gaadi',
 'repair servicing serviced repairs workshop garage mechanic dealership dealer',
 'defect defective malfunction fault faulty damage damaged broken',
 'warranty guarantee replacement replaced',
 'refund reimbursement compensation damages repay repayment',
 'invoice bills receipt receipts payment paid transaction',
 'eviction evicted vacate possession',
 'rent rental tenant landlord tenancy lease premises',
 'deposit security advance',
 'agreement contract contractual promise breach',
 'fraud fraudulent cheating cheated deception dishonest scam',
 'transfer bank banking upi account debit debited',
 'salary wages arrears remuneration unpaid',
 'termination fired dismissed dismissal terminated',
 'employment employee employer job workplace',
 'minor child custody children guardianship',
 'accident collision injured injuries injury',
 'hospital doctor patient medical treatment',
 'policy insurance insurer insured',
 'police fir arrest arrested complaint',
 'evidence documents documentary records proof',
]
def by_facts(rows,story):
    def vector(text):
        words=set(re.findall(r'[a-z]+',text.lower()))
        return {i for i,cluster in enumerate(CONCEPTS) if words.intersection(cluster.split())}
    target=vector(story)
    def score(row):
        terms=vector(row['text'])
        return len(target&terms)/max(1,(len(terms)*len(target))**.5)
    return sorted(rows,key=score,reverse=True) if target else rows

def repair_example(text):
    s=text.lower()
    if not (re.search(r'\b(engine|crank|motor oil)\b',s) and re.search(r'servic|repair|garage|workshop',s) and re.search(r'\b(car|vehicle|bike|scooter|motorcycle|dealership)\b',s)):
        return None
    return dict(title='Harcharan Singh v. Shsri Dadu Autos (P) Ltd',
        label='District Consumer Commission · 20 September 2021 · selected example',
        reason='The commission dismissed the complaint. It relied on the signed job sheet and the mechanic’s account of the crank repair. The customer supplied no expert testimony to challenge that explanation.',
        limit='Both accounts concern engine servicing. That dispute turned on an oil change and a particular repair record. Compare your job card with an independent assessment of what caused the damage. This decision does not establish a universal expert-report requirement.',
        url='https://www.casemine.com/judgement/in/61539bf79fca1926d51ac0ed?target=amp_references')
