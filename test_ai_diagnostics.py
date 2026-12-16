import asyncio, json, unittest
from unittest.mock import patch, AsyncMock
import httpx
from app import synthesize

class Diagnostics(unittest.TestCase):
    def simulate(self,code,body):
        response=httpx.Response(code,json=body,request=httpx.Request('POST','https://example.org'))
        with patch.dict('os.environ',{'GEMINI_API_KEY':'test-only-key','GEMINI_MODEL':'gemini-3.5-flash-lite'}), patch('app.httpx.AsyncClient') as c:
            c.return_value.__aenter__.return_value.post=AsyncMock(return_value=response)
            return asyncio.run(synthesize('salary',[{'id':'E1','text':'Synthetic fixture'}]))
    def test_status(self):
        for code in [400,403,404,429,503]:
            self.assertIn(str(code),self.simulate(code,{'error':{'message':'secret'}})[1])
    def test_valid_parts(self):
        data=json.dumps({'findings':[{'claim':'Fixture','category':'outcome','evidence_ids':['E1']}]})
        self.assertEqual(len(self.simulate(200,{'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'ignored','thought':True},{'text':data[:15]},{'text':data[15:]}]}}]})[0]),1)
    def test_max_tokens(self):
        self.assertIn('MAX_TOKENS',self.simulate(200,{'candidates':[{'finishReason':'MAX_TOKENS'}]})[1])
    def test_invalid_citation(self):
        d=json.dumps({'findings':[{'claim':'Fixture','evidence_ids':['E9']}]})
        self.assertIn('citation validation',self.simulate(200,{'candidates':[{'content':{'parts':[{'text':d}]}}]})[1])
    def test_invalid_json(self):
        self.assertIn('invalid structured',self.simulate(200,{'candidates':[{'content':{'parts':[{'text':'not json'}]}}]})[1])
