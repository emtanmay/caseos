import unittest
from unittest.mock import patch,AsyncMock
from fastapi.testclient import TestClient
from app import app
from rag import index,stats
from ingest import prepare

class LibraryTests(unittest.TestCase):
 def setUp(self):
    self.enterContext(patch('archive.retrieve',new=AsyncMock(return_value={'passages':[],'state':'unavailable'})))
    self.client=TestClient(app)
 def test_examples(self):
    for q,key in [('My car clutch was faulty under warranty','GABGOTRA'),('cheque bounced twice after notice','LEATHERS'),('denied insurance claim','ASHOK'),('builder delayed possession of apartment','PIONEER'),('online speech offensive post','SHREYA'),('interest on delayed income tax refund','SANDVIK'),('hospital negligence patient treatment','MEDICAL')]:
        with self.subTest(q=q):
            result=self.client.post('/api/library/search',json={'text':q}).json()
            self.assertIn(key,result['passages'][0]['title'])
 def test_abstain(self):
    for q in ['my landlord refuses to refund deposit','police arrested me','what are my rights']:
        self.assertEqual(index().search(q),[])
 def test_attribution(self):
    self.assertGreaterEqual(stats()['judgments'],11)
    for doc,page,text,*_ in index().rows:
        self.assertIn('CC-BY',doc['credit'])
        self.assertIn(text,next(p['text'] for p in doc['pages'] if p['number']==page))
 def test_rejected_feed(self):
    with self.assertRaises(ValueError):prepare({'source':{'pdf_url':'https://example.org','license':'unknown'}},[])
 def test_no_remote(self):
    with patch('app.fetch',side_effect=AssertionError),patch('universal.generate',side_effect=AssertionError):
        self.assertTrue(self.client.post('/api/library/search',json={'text':'car warranty defect'}).json()['passages'])
 def test_grounding(self):
    async def generate(_,data):
        first=data['passages'][0]
        return dict(answer='fixture',examples=[dict(id=first['id'],quote=q,decision='fixture',comparison='fixture') for q in [first['text'][:100],'Completely fabricated quotation that must be dropped.']])
    with patch('universal.retrieve_cases',new=AsyncMock(side_effect=TimeoutError)),patch('universal.structured',side_effect=generate):
        data=self.client.post('/api/guide',json=dict(story='my flat possession was delayed by builder',role='claim',language='en-IN',consent=True)).json()
        self.assertEqual(len(data['examples']),1)
        self.assertEqual(data['examples'][0]['source']['id'],'L1')
