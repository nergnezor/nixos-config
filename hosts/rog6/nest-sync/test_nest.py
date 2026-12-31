import unittest,datetime,sqlite3
from unittest.mock import patch
import nest as n

class Checks(unittest.TestCase):
 def setUp(self):
  n.db=sqlite3.connect(':memory:')
  n.db.execute('CREATE TABLE clips(k TEXT PRIMARY KEY,media INTEGER,size INTEGER,sha TEXT,saved INTEGER)')
 def tearDown(self):
  n.db.close()
 def test_date(self):
  t=datetime.datetime(2027,1,1,0,10)
  self.assertEqual(n.stamp(t,'23:50:30'),datetime.datetime(2026,12,31,23,50,30))
 def test_queue(self):
  for key in ('Kamera','Kamera','Ringklocka'):n.queue(key,(2,17))
  self.assertEqual(n.db.execute('select count(*) from clips').fetchone()[0],2)
 def test_download(self):
  text='Row: 0 _id=42, _size=9802, _display_name=Kamera Rörelse 2026-12-31 13-00-15.mp4'
  with patch.object(n,'shell',return_value=text):
   self.assertEqual(n.downloads(),{'Kamera/2026-12-31_13-00-15':(42,9802)})
 def test_focus(self):
  with patch.object(n,'focus',return_value='launcher'):
   with self.assertRaises(n.Stop): n.tap((1,2,3,4))
 def test_busy(self):
  with patch.object(n,'connect'),patch.object(n,'downloads',return_value={}),patch.object(n,'shell',return_value='mWakefulness=Awake') as calls:
   with self.assertRaisesRegex(n.Stop,'busy'):n.cycle()
   self.assertEqual(calls.call_count,1)
if __name__=='__main__':unittest.main()
