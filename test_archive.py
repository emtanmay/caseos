import asyncio, hashlib, unittest
from unittest.mock import patch,AsyncMock
import httpx
from fastapi.testclient import TestClient
from app import app
import archive
from batch.process import COUNTS
from rag import tokens

Q='SecretXYZ dealership damaged my car after servicing and refused warranty repairs'
EXCERPT='The dealer refused warranty repairs for a damaged car. The court considered the workshop records documenting the reported fault.'
BLOCK=['high_courts','train',10,1,900,4,hashlib.sha256(b'good').hexdigest(),[]]

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        archive.CACHE.clear()
        self.client=TestClient(app)
    def test_complete(self):
        data=archive.directory()
        for court,splits in COUNTS.items():
            for split,total in splits.items():
                expected=0
                for b in data['blocks']:
                    if b[:2]==[court,split]:
                        self.assertEqual(expected,b[2])
                        self.assertEqual(len(b[-1]),len(data['labels']))
                        expected+=b[3]
                self.assertEqual(expected,total)
        self.assertEqual(archive.stats()['rows'],14650082)
    def test_bad_range_or_checksum(self):
        async def run(code,where,data):
            async def send(req):
                self.assertEqual(req.headers['range'],'bytes=900-903')
                self.assertNotIn('SecretXYZ',str(req.url))
                return httpx.Response(code,headers={'Content-Range':where},stream=httpx.ByteStream(data))
            async with httpx.AsyncClient(transport=httpx.MockTransport(send)) as client:
                return await archive.fetch(client,BLOCK)
        for args in [(200,'bytes 900-903/904',b'good'),(206,'bytes 500-503/904',b'good'),(206,'bytes 900-903/904',b'evil')]:
            with self.assertRaises(ValueError):asyncio.run(run(*args))
        self.assertFalse(archive.CACHE)
        self.assertEqual(asyncio.run(run(206,'bytes 900-903/904',b'good')),b'good')
    def test_filter(self):
        with patch('archive.decode',return_value=[s.encode() for s in [EXCERPT,EXCERPT.replace('car','telephone'),EXCERPT+' POCSO',EXCERPT+' 1234567890','The car had been damaged in an accident. The insurance company surveyed the workshop repairs and rejected the claim for damage.']]):
            hits=archive.rank(b'',BLOCK,'dealer',set(tokens(Q)))
            self.assertEqual([h[1]['text'] for h in hits],[EXCERPT])
    def test_partial(self):
        with patch('archive.fetch',new=AsyncMock(side_effect=[b'',TimeoutError(),ValueError()])),patch('archive.decode',return_value=[EXCERPT.encode()]):
            response=self.client.post('/api/library/search',json=dict(text=Q,include_archive=True)).json()
            self.assertEqual(response['archive']['state'],'partial')
            self.assertEqual(response['archive']['checked'],1)
            self.assertEqual(response['archive']['passages'][0]['text'],EXCERPT)
    def test_guide_quotes(self):
        source=dict(kind='archive',id='B1',case_id='high_courts/test/12',title='High Court',text=EXCERPT)
        async def analyze(_,data):
            self.assertIn('B1',[e['id'] for e in data['passages']])
            return dict(answer='fixture',examples=[dict(id='B1',quote=q,comparison='test',decision='test') for q in ['This fake text must never be returned.',EXCERPT]])
        with patch('universal.structured',side_effect=analyze),patch('universal.retrieve_cases',side_effect=TimeoutError()),patch('archive.retrieve',return_value=dict(passages=[source])):
            r=self.client.post('/api/guide',json=dict(story=Q,role='claim',language='en-IN',consent=True)).json()
            self.assertEqual([e['quote'] for e in r['examples']],[EXCERPT])
    def test_no_topic(self):
        with patch('archive.fetch',side_effect=AssertionError) as fetch:
            self.assertEqual(asyncio.run(archive.retrieve('what are my rights'))['state'],'no_topic')
            fetch.assert_not_called()
    def test_reviewed_warranty(self):
        sc=[b for b in archive.select('dealer',None) if b[0]=='supreme_court']
        self.assertEqual(sc[0][6],archive.WARRANTY_PAGE)
        self.assertTrue(sc[0][2]<=4656<sc[0][2]+sc[0][3])
    def test_outage(self):
        with patch('archive.retrieve',side_effect=TimeoutError()):
            r=self.client.post('/api/library/search',json=dict(text='My car clutch was faulty under warranty',include_archive=True)).json()
            self.assertEqual(r['archive']['state'],'unavailable')
            self.assertTrue(r['passages'])
