from remote import *
import json,re,collections,pathlib
def inventory(c):
 out={}
 for person in ('erik','jaz','rio'):
  for d in c.listPath(share,'/Foton/'+person):
   if d.isDirectory and re.fullmatch('(?:[0-9]{4}|Okänt år)',d.filename):
    folder=person+'/'+d.filename
    for f in c.listPath(share,'/Foton/'+folder,timeout=60):
     if not f.isDirectory:out[folder+'/'+f.filename]=f.file_size
 return out
if __name__=='__main__':
 c=connect()
 import os
 os.umask(0o077)
 disk=pathlib.Path('disk.sha')
 if disk.exists():
  assert disk.read_text()==marker(c)
 else:
  with disk.open('x') as out:out.write(marker(c))
 a=inventory(c)
 json.dump(a,open('sg.json','w'))
 src={x['Path']:x['Size'] for x in json.load(open('wd.json')) if x['Path'].count('/')==2}
 print('sg',len(a),sum(a.values()),'matching',sum(a.get(k)==v for k,v in src.items()),'conflicts',sum(k in a and a[k]!=v for k,v in src.items()),'missing',len(src.keys()-a.keys()),sum(src[k] for k in src.keys()-a.keys()),'extras',len(a.keys()-src.keys()))
 print('filtered',sum(bool(re.search(r'messenger|screen.?shot|skärmavbild|skärmdump',k,re.I)) for k in src))
