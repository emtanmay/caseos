import unittest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from app import app,rank_evidence,synthesize
import asyncio
class ResearchTests(unittest.TestCase):
 def setUp(self): self.client=TestClient(app)
 def test_rank(self):
  rows=[{'text':'unrelated issue'},{'text':'salary payment salary agreement'}]
  self.assertIn('salary',rank_evidence(rows,'salary')[0]['text'])
 def test_brief(self):
  async def fake(path,params=None):
   if path.endswith('/search'):return {'data':[{'id':'fixture','title':'Synthetic test fixture','source':{'pdf_url':'https://example.org/fixture.pdf'}}]}
   return {'pages':[{'number':3,'text':'Synthetic test evidence: the salary agreement is relevant to the outstanding salary dispute.'}]}
  with patch('app.cc_search',new=AsyncMock(return_value={'data':[]})),patch('app.fetch',side_effect=fake):
   r=self.client.post('/api/research',json={'query':'salary agreement'})
   self.assertEqual(r.status_code,200);d=r.json();self.assertEqual(d['evidence'][0]['page'],3);self.assertEqual(d['evidence'][0]['id'],'E1');self.assertEqual(d['findings'],[])
 def test_empty(self):
  with patch('app.cc_search',new=AsyncMock(return_value={'data':[]})),patch('app.fetch',new=AsyncMock(return_value={'data':[]})):
   d=self.client.post('/api/research',json={'query':'salary','use_ai':True}).json();self.assertEqual(d['evidence'],[]);self.assertEqual(d['findings'],[])
 def test_invalid_court(self): self.assertEqual(self.client.post('/api/research',json={'query':'salary','court':'bad'}).status_code,400)
 def test_statute_invalid(self): self.assertEqual(self.client.get('/api/statute/unknown/1').status_code,400)
 def test_headers(self): self.assertEqual(self.client.get('/api/config').headers['cache-control'],'no-store')
 def test_no_ai_key(self):
  with patch.dict('os.environ',{'GEMINI_API_KEY':''}):self.assertEqual(asyncio.run(synthesize('salary',[]))[0],[])
if __name__=='__main__': unittest.main()

