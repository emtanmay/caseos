from unittest import TestCase
from unittest.mock import patch,AsyncMock
from fastapi.testclient import TestClient
from app import app
from matching import plan,fuse,bounded
from focused import TOPICS
import asyncio

class MatchingTests(TestCase):
 def setUp(self):
    self.enterContext(patch('archive.retrieve',new=AsyncMock(return_value={'passages':[],'state':'unavailable'})))
    self.c=TestClient(app)
    self.data=dict(story='SecretXYZ dealership damaged my car engine after servicing',language='en-IN',role='claim',consent=True)
 def test_private(self):
    q=plan(self.data['story'],['SecretXYZ'],TOPICS)
    self.assertEqual(q[0],'vehicle repair')
    self.assertNotIn('SecretXYZ',str(q))
 def test_timeout(self):
    self.assertEqual(asyncio.run(bounded(asyncio.sleep(1),.001,'partial')),'partial')
 def test_consensus(self):
    self.assertEqual(fuse([[{'id':'a'},{'id':'b'}],[{'id':'b'}]]).most_common()[0][0],'b')
 def test_outage(self):
    with patch('universal.generate',side_effect=RuntimeError),patch('app.fetch',side_effect=RuntimeError) as f,patch('app.cc_search',side_effect=RuntimeError):
        d=self.c.post('/api/intake',json=self.data).json()
        self.assertTrue(d['questions'])
        result=self.c.post('/api/guide',json=self.data).json()
        self.assertTrue(result['fallback'])
        self.assertFalse(result['examples'])
        self.assertNotIn('SecretXYZ',str(f.call_args_list))
        self.assertEqual(result['providers']['Kanoon.dev']['failed'],3)
 def test_partial(self):
    async def fake(path,params=None):
        if params:return {'data':[dict(id='case',title='Fixture',source={'pdf_url':'https://example.org/source'})]}
        return {'pages':[{'number':2,'text':'Vehicle repair compensation was dismissed for lack of evidence.'}]}
    with patch('app.fetch',side_effect=fake),patch('app.cc_search',side_effect=RuntimeError),patch('universal.generate',return_value='invalid'):
        d=self.c.post('/api/guide',json=self.data).json()
        self.assertEqual(d['listings'],1)
        self.assertTrue(d['sources'])
        self.assertTrue(d['fallback'])
 def test_unknown(self):
    self.assertEqual(plan('xyz abc',[],TOPICS),[])
 def test_concept_similarity(self):
    from matching import by_facts
    rows=[dict(text='insurance policy premiums'),dict(text='automobile workshop servicing')]
    self.assertIs(by_facts(rows,'car repair')[0],rows[1])
 def test_curated_scope(self):
    from matching import repair_example
    self.assertIsNone(repair_example('My laptop repair failed'))
    self.assertIsNone(repair_example('The car dealer will not refund my booking'))
    self.assertTrue(repair_example('My car engine failed after servicing'))
