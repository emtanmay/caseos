import unittest
from unittest.mock import patch,AsyncMock
from laws import COURTS,checked,refs,provision
from focused import understand,FocusRequest

class LawTests(unittest.IsolatedAsyncioTestCase):
 async def test_court_filters(self):
    self.assertEqual(len(COURTS),26)
    with patch('app.fetch',new=AsyncMock(return_value={'data':[]})) as f:
        for code in COURTS:
            await understand(FocusRequest(topic='other',public_query='repair',court=code))
            self.assertEqual(f.await_args.args[1]['court'],code)
 def test_refs(self):
    self.assertEqual(refs(['IPC 498A','ipc 498a','../x','bad 10']),['ipc 498a'])
 async def test_match(self):
    q='example provision for testing the exact passage'
    with patch('app.fetch',new=AsyncMock(return_value=dict(act='bnss-2023',number='482',text=q))):
        row=await provision('bnss 482')
        self.assertIsNone(await provision('bns 482'))
        item=dict(ref='bnss 482',test='a',response='b',quote=q)
        self.assertTrue(checked([item],{row['ref']:row}))
        item['quote']+=' wrong'
        self.assertFalse(checked([item],{row['ref']:row}))
