import unittest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from app import app,extract
class Tests(unittest.TestCase):
 def test_home(self): self.assertEqual(TestClient(app).get('/').status_code,200)
 def test_search(self):
  with patch('app.cc_search',new=AsyncMock(return_value={'data':[]})),patch('app.fetch',new=AsyncMock(return_value={'data':[{'id':'fixture'}]})):
   self.assertEqual(TestClient(app).get('/api/search?q=deposit').json()['data'][0]['id'],'fixture')
 def test_case(self):
  with patch('app.fetch',new=AsyncMock(side_effect=[{'title':'Synthetic test fixture'},{'pages':[{'number':2,'text':'In our view the deposit agreement is relevant to this dispute.'}]}])):
   d=TestClient(app).get('/api/case/fixture?q=deposit').json();self.assertEqual(d['passages'][0]['page'],2)
 def test_processing(self):
  with patch('app.fetch',new=AsyncMock(side_effect=[{}, {'status':'processing','retry_after':'5'}])):
   self.assertEqual(TestClient(app).get('/api/case/fixture').json()['status'],'processing')
 def test_invalid(self): self.assertEqual(TestClient(app).get('/api/search?q=deposit&court=bad').status_code,400)
if __name__=='__main__':unittest.main()

