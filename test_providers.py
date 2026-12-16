import unittest
from unittest.mock import patch,AsyncMock
from fastapi.testclient import TestClient
from fastapi import HTTPException
from app import app
class ProviderTests(unittest.TestCase):
 def test_alternative(self):
  with patch('providers.cc_fetch',new=AsyncMock(return_value={'results':[{'case_id':'abc','title':'Test fixture','court':'Supreme Court','url':'https://courtsandcases.com/case/abc'}]})):
   self.assertEqual(TestClient(app).get('/api/search?q=salary').json()['data'][0]['id'],'cc_abc')
 def test_failover(self):
  with patch('app.cc_search',new=AsyncMock(side_effect=HTTPException(503))),patch('app.fetch',new=AsyncMock(return_value={'data':[{'id':'fixture'}]})):
   self.assertEqual(TestClient(app).get('/api/search?q=salary').json()['data'][0]['id'],'fixture')
 def test_outcome_only(self):
  with patch('providers.cc_fetch',new=AsyncMock(return_value={'title':'Test fixture','outcome':{'label':'dismissed','sentence':'The appeal is dismissed.'}})):
   d=TestClient(app).get('/api/case/cc_abc').json();self.assertEqual(d['status'],'metadata_only');self.assertEqual(d['passages'][0]['text'],'The appeal is dismissed.')
 def test_both_down(self):
  with patch('app.cc_search',new=AsyncMock(side_effect=HTTPException(503))),patch('app.fetch',new=AsyncMock(side_effect=HTTPException(503))):
   self.assertEqual(TestClient(app).get('/api/search?q=salary').status_code,503)
