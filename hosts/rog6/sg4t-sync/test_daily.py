"""Run from a private test copy of the scripts with a dummy share.local."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import hashlib
from pathlib import Path
import tempfile
import os
import daily_photos as d

class Disk:
    def __init__(self):
        self.data = {}
        self.dirs = {'/'}
    def listPath(self, share, parent):
        return [SimpleNamespace(filename=Path(p).name,isDirectory=p in self.dirs)
                for p in set(self.data)|self.dirs if p!='/' and str(Path(p).parent)==parent]
    def createDirectory(self, share, name):
        self.dirs.add(name)
    def close(self): pass
    def retrieveFile(self, share, path, f, **kw):
        f.write(self.data[path])
    def storeFile(self, share, path, f, **kw):
        assert path not in self.data
        self.data[path]=f.read()
    def rename(self, share, src, dst, **kw):
        assert dst not in self.data
        self.data[dst]=self.data.pop(src)
    def getAttributes(self, share, path):
        return SimpleNamespace(file_size=len(self.data[path]))

class Check(unittest.TestCase):
    def test_paths(self):
        for p in ('../2026/a.jpg','jaz/2026/../a','rio/2026/Messenger.jpg','erik/2026/Screenshot.jpg'):
            self.assertFalse(d.selected(p))
        self.assertTrue(d.selected('jaz/Okänt år/a.jpg'))

    def test_roundtrip(self):
        a,b=Disk(),Disk()
        k='erik/2026/photo.jpg'
        path='/Foton/'+k
        row=dict(Path=k,Size=3,ModTime='1')
        a.data[path]=b'abc'
        with patch.object(d.cp,'target',return_value=b):
            first=d.process(row,None,None,a,b)
            self.assertEqual(first[2],'added')
            self.assertEqual(d.process(row,None,3,a,b)[2],'matched')
            self.assertIsNone(d.process(row,(3,'1',*first[:2]),3,a,b))
            a.data[path]=b'new'
            row['ModTime']='2'
            version=d.process(row,(3,'1',*first[:2]),3,a,b)
            self.assertEqual(version[2],'versioned')
            self.assertEqual(b.data[path],b'abc')
            self.assertEqual(b.data[version[1]],b'new')
            self.assertEqual(d.process(row,None,3,a,b),version)
            self.assertEqual(len(b.data),2)

    def test_failure(self):
        old=Path.cwd()
        with tempfile.TemporaryDirectory() as td:
            os.chdir(td)
            try:
                with patch.object(d,'source_list',return_value=[dict(Path='rio/2026/x.jpg',Size=3,ModTime='1')]), patch.object(d.cp,'inventory',return_value={}), patch.object(d.cp,'target',return_value=Disk()), patch.object(d.cp,'source',return_value=Disk()):
                    self.assertFalse(d.run())
                    self.assertFalse(Path('last-complete').exists())
            finally:os.chdir(old)

if __name__=='__main__':unittest.main()
