import unittest
from unittest.mock import patch,AsyncMock
from fastapi.testclient import TestClient
from fastapi import HTTPException
from app import app
class FocusedTests(unittest.TestCase):
 def setUp(self):self.client=TestClient(app)
 def test_combines_sources_and_deduplicates(self):
  cc={'data':[{'id':'cc_x','title':'Synthetic CC fixture','court':{'name':'High Court'},'html_url':'https://courtsandcases.com/case/x'}]}
  kn={'data':[{'id':'kn_x','title':'Synthetic Kanoon fixture','court':{'name':'Supreme Court'},'source':{'pdf_url':'https://example.org/fixture.pdf'}}]}
  async def fake(path,params=None):
   if path.endswith('/search'):return kn
   return {'pages':[{'number':2,'text':'Synthetic fixture: the employment salary agreement was relevant to the dispute.'}]}
  with patch('app.cc_search',new=AsyncMock(return_value=cc)) as c,patch('app.fetch',side_effect=fake),patch('app.cc_case',new=AsyncMock(return_value=({'html_url':'https://courtsandcases.com/case/x'},'Synthetic fixture: the appeal was dismissed.'))):
   d=self.client.post('/api/understand',json={'topic':'salary','use_ai':False}).json()
   self.assertEqual(len(d['matches']),2);self.assertEqual(c.await_count,2);self.assertEqual(len(d['evidence']),2);self.assertEqual(len(d['questions']),3)
   self.assertTrue(any(e['page']==2 for e in d['evidence']))
 def test_both_providers_down(self):
  with patch('app.cc_search',new=AsyncMock(side_effect=HTTPException(503))),patch('app.fetch',new=AsyncMock(side_effect=HTTPException(503))):
   d=self.client.post('/api/understand',json={'topic':'rent'}).json();self.assertEqual(d['matches'],[]);self.assertEqual(d['findings'],[]);self.assertEqual(d['providers']['Kanoon.dev']['failed'],2)
 def test_unknown_topic(self):self.assertEqual(self.client.post('/api/understand',json={'topic':'bad'}).status_code,400)
 def test_other_needs_query(self):self.assertEqual(self.client.post('/api/understand',json={'topic':'other'}).status_code,400)
 def test_provider_limit(self):
  cc={'data':[{'id':'cc_'+str(i),'title':'Fixture '+str(i)} for i in range(10)]}
  with patch('app.cc_search',new=AsyncMock(return_value=cc)),patch('app.fetch',new=AsyncMock(side_effect=HTTPException(503))),patch('app.cc_case',new=AsyncMock(return_value=({},None))) as details:
   d=self.client.post('/api/understand',json={'topic':'rent'}).json();self.assertEqual(len(d['matches']),10);self.assertEqual(details.await_count,4)
 def test_no_evidence_no_ai(self):
  with patch('app.cc_search',new=AsyncMock(return_value={'data':[]})),patch('app.fetch',new=AsyncMock(return_value={'data':[]})),patch('app.synthesize',new=AsyncMock()) as ai:
   d=self.client.post('/api/understand',json={'topic':'salary'}).json();self.assertEqual(d['findings'],[]);ai.assert_not_called()


 def test_focused_followup_and_private_narrative(self):
  with patch('app.cc_search',new=AsyncMock(return_value={'data':[]})) as cc,patch('app.fetch',new=AsyncMock(return_value={'data':[]})) as kn:
   d=self.client.post('/api/understand',json={'topic':'salary','focus':'evidence','private_story':'private name XYZ','use_ai':False}).json()
   self.assertEqual(d['focus'],'evidence')
   self.assertEqual(d['topic_key'],'salary')
   self.assertIn('burden of proof',d['queries'][1])
   self.assertNotIn('private name XYZ',str(cc.await_args_list)+str(kn.await_args_list))
 def test_custom_requires_question(self):
  self.assertEqual(self.client.post('/api/understand',json={'topic':'salary','focus':'custom'}).status_code,400)
 def test_custom_query(self):
  with patch('app.cc_search',new=AsyncMock(return_value={'data':[]})),patch('app.fetch',new=AsyncMock(return_value={'data':[]})):
   d=self.client.post('/api/understand',json={'topic':'other','public_query':'contract dispute','focus':'custom','public_question':'written notice','use_ai':False}).json()
   self.assertEqual(d['queries'],['contract dispute','contract dispute written notice'])
 def test_missing_url_stays_missing(self):
  with patch('app.cc_search',new=AsyncMock(return_value={'data':[{'id':'cc_fixture','title':'Fixture'}]})),patch('app.fetch',new=AsyncMock(return_value={'data':[]})),patch('app.cc_case',new=AsyncMock(return_value=({},None))):
   d=self.client.post('/api/understand',json={'topic':'salary','use_ai':False}).json()
   self.assertIsNone(d['matches'][0]['url'])
