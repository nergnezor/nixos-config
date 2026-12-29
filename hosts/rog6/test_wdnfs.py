"""Offline and opt-in read-only tests for WD. Run beside wdnfs.py."""
import contextlib
import io
import os
import unittest
import wdnfs

class Reader(unittest.TestCase):
    def test_ranges(self):
        for value, expected in [(None,(0,100)),('bytes=1-15',(1,16)),
                ('bytes=97-',(97,100)),('bytes=-10',(90,100)),('bytes=6-120',(6,100))]:
            self.assertEqual(wdnfs.span(value,100), expected)
        for value in ('bytes=4-1','bytes=100-','bytes=-0','bytes=1-2,5-6','bytes=-'):
            with self.assertRaises(ValueError):
                wdnfs.span(value,100)

    def test_paths(self):
        for path in ('../jaz','/tv','dir//file','dir/./file','dir/../x','x\x00y'):
            with self.assertRaises(ValueError):
                wdnfs.relative(path)

    @unittest.skipUnless(os.getenv('WD_TEST_READ')=='1','requires local WD')
    def test_read(self):
        with contextlib.closing(wdnfs.Client()) as client:
            for root in ('film','tv','Foton/erik','Foton/jaz'):
                row=next(x for x in client.inventory(root) if x['Size']>=4096)
                with client.file(root+'/'+row['Path']) as (fh,size,_):
                    self.assertEqual(size,row['Size'])
                    out=io.BytesIO()
                    client.transfer(fh,out,size-4096,4096)
                    self.assertEqual(len(out.getvalue()),4096)
