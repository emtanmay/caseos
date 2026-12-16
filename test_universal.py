import unittest,base64
from unittest.mock import patch,AsyncMock
from fastapi.testclient import TestClient
from app import app
class UniversalTests(unittest.TestCase):
 def setUp(self):self.c=TestClient(app)
 def test_home(self):
  r=self.c.get('/');self.assertEqual(r.status_code,200);self.assertIn('Know where you stand',r.text);self.assertEqual(self.c.get('/openapi.json').json()['info']['version'],'0.7')
 def test_topics(self):
  d=self.c.get('/api/topics').json();self.assertTrue({'cyber','cheque','road','civic','builder','insurance'}<=set(d))
 def test_photo_requires_consent(self):
  self.assertEqual(self.c.post('/api/read-photo',json={'data':'a'*20,'mime':'image/jpeg','consent':False}).status_code,422)
 def test_photo_validates_signature(self):
  self.assertEqual(self.c.post('/api/read-photo',json={'data':base64.b64encode(b'not a real image').decode(),'mime':'image/png','consent':True}).status_code,400)
 def test_photo_mock(self):
  with patch('universal.generate',new=AsyncMock(return_value='Mock text')) as gen:
   r=self.c.post('/api/read-photo',json={'data':base64.b64encode(b'\x89PNG\r\n\x1a\n'+b'x'*20).decode(),'mime':'image/png','consent':True});self.assertEqual(r.json()['text'],'Mock text');gen.assert_awaited_once()
 def test_translate(self):
  with patch('universal.generate',new=AsyncMock(return_value='अनुवाद')):
   self.assertEqual(self.c.post('/api/translate',json={'text':'hello','language':'hi-IN','consent':True}).json()['text'],'अनुवाद')
 def test_translate_invalid(self):
  self.assertEqual(self.c.post('/api/translate',json={'text':'hello','language':'invalid','consent':True}).status_code,400)
 def test_workspace(self):self.assertEqual(self.c.get('/workspace').status_code,200)
