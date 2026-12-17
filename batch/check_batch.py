import json,io,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq
from process import process,Remote,matcher,LABELS
from lookup import locate
from verify import check

class Checks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.file=self.base/'source.parquet'
        pq.write_table(pa.table({'full_text':['Insurance policy','car warranty',None]*1673}),self.file,row_group_size=900)
    def run_part(self,*args):
        return process('supreme_court','test',self.base,*args,source=self.file)
    def test_all(self):
        self.run_part()
        with self.assertRaises(ValueError):check(self.base)
        r=check(self.base,['insurance'],partial=True)
        self.assertEqual(r['matching_rows'],1673)
        self.assertEqual(r['first_matches'][1][-1],3)
        folder=next(self.base.glob('supreme_court*'))
        self.assertEqual(locate(folder,901,self.file)['record']['full_text'],'car warranty')
        (folder/'topics.u64.gz').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):check(self.base,partial=True)
    def test_part(self):
        m=self.run_part(511,1802)
        self.assertEqual((m['rows'],m['readable'],m['matched']),(1291,861,861))
        folder=next(self.base.glob('supreme_court*'))
        self.assertEqual(locate(folder,511,self.file)['labels'],['dealer'])
        with self.assertRaises(IndexError):locate(folder,510,self.file)
    def test_remote(self):
        blob=self.file.read_bytes()
        with patch('process.fetch',side_effect=lambda url,a,b:(blob[a:b+1],len(blob))):
            r=Remote('test')
            self.assertEqual(r.seek(-4,2),len(blob)-4)
            self.assertEqual(r.read(),b'PAR1')
            self.assertEqual(pq.ParquetFile(r).metadata.num_rows,5019)
    def test_terms(self):
        score=matcher()
        self.assertEqual(score('retheft'),0)
        self.assertTrue(score('theft')&(1<<LABELS.index('theft')))
if __name__=='__main__':unittest.main()
