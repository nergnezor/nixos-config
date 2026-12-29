from inventory import *
from pathlib import Path
import os,fcntl,secrets,time,tempfile,sys
os.umask(0o077)
os.chdir(Path(__file__).resolve().parent)
def log(*msg):print(time.strftime('%F %T'),*msg,flush=True)
def source():
 smb_structs.SUPPORT_SMB2=True
 w=SMBConnection('guest','','ROG6','WD',is_direct_tcp=True)
 assert w.connect('192.168.1.16',445,timeout=12) and w.isUsingSMB2
 return w
def target():
 c=connect()
 assert marker(c)==Path('disk.sha').read_text()
 return c
class Digest:
 def __init__(self):self.sha=hashlib.sha256();self.size=0
 def write(self,b):self.sha.update(b);self.size+=len(b);return len(b)
 def tell(self):return self.size
CHUNK=64*1024*1024
def verify(c,p,size,sha):
 d=Digest()
 if size<=CHUNK:
  c.retrieveFile(share,p,d,timeout=120)
 else:
  for offset in range(0,size,CHUNK):
   r=target()
   try:
    n=min(CHUNK,size-offset)
    r.retrieveFileFromOffset(share,p,d,offset=offset,max_length=n,timeout=120)
    assert d.size==offset+n
   finally:r.close()
 assert d.size==size and d.sha.hexdigest()==sha

def send(c,tmp,f,size):
 if size<=CHUNK:
  c.storeFile(share,tmp,f,timeout=120)
  return
 for offset in range(0,size,CHUNK):
  r=target()
  try:
   block=f.read(CHUNK)
   assert len(block)==min(CHUNK,size-offset)
   r.storeFileFromOffset(share,tmp,io.BytesIO(block),offset=offset,truncate=offset==0,timeout=120)
   assert r.getAttributes(share,tmp).file_size==offset+len(block)
  finally:r.close()

def run():
 c=target();w=source()
 a=inventory(c)
 keys={p.casefold() for p in a}
 rows=json.load(open('wd.json'))
 skipped=0;pending=[]
 for x in rows:
  p=x['Path']
  if not re.fullmatch(r'(erik|jaz|rio)/(?:[0-9]{4}|Okänt år)/[^/]+',p):continue
  if p.casefold() in keys:continue
  if re.search(r'messenger|screen.?shot|skärmavbild|skärmdump|[?*:"<>|\\]',p,re.I) or Path(p).name.startswith('.'):
   skipped+=1;continue
  pending.append((p,x['Size']))
 pending.sort(key=lambda x:(Path(x[0]).suffix.lower() not in (".jpg",".jpeg",".png",".heic",".gif",".bmp",".webp",".psd"),x[1]>CHUNK,-int(x[0].split('/')[1].replace('Okänt år','0')),x[0]))
 log('pending',len(pending),sum(n for _,n in pending),'excluded',skipped)
 count=total=0
 refresh=time.monotonic()
 parts={}
 for entry in c.listPath(share,'/Foton'):
  if re.fullmatch(r'[.]rog-[0-9a-f]{32}[.]part',entry.filename) and entry.file_size>0:
   parts.setdefault(entry.file_size,[]).append('/Foton/'+entry.filename)
 for p,size in pending:
  if Path('pause').exists():log('paused');return
  dst='/Foton/'+p
  if time.monotonic()-refresh>75 or size>CHUNK:
   c.close();w.close()
   c=target();w=source();refresh=time.monotonic()
  tmp='/Foton/.rog-'+secrets.token_hex(16)+'.part'
  with tempfile.SpooledTemporaryFile(max_size=8388608,dir='.') as f:
   w.retrieveFile('media',dst,f,timeout=120)
   assert f.tell()==size
   f.seek(0)
   sha=hashlib.file_digest(f,'sha256').hexdigest()
   f.seek(0)
   if size>CHUNK:
    c.close();c=target()
   for old in list(parts.get(size,[])):
    try:verify(c,old,size,sha)
    except AssertionError:continue
    tmp=old
    parts[size].remove(old)
    break
   else:
    send(c,tmp,f,size)
    verify(c,tmp,size,sha)
   if size>CHUNK:
    c.close();c=target()
   c.rename(share,tmp,dst,timeout=60)
   assert c.getAttributes(share,dst).file_size==size
   if count==0:verify(c,dst,size,sha)
  with open('verified.jsonl','a') as v:v.write(json.dumps([p,size,sha])+'\n')
  count+=1;total+=size
  if count<=3 or count%25==0:log('verified',count,total)
 c.close();w.close()
 log('complete',count,total)
if __name__=='__main__':
 lock=open('copy.lock','a')
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 Path('copy.pid').write_text(str(os.getpid()))
 for retry in range(6):
  try:run();break
  except Exception as e:
   log('error',type(e).__name__,__import__('traceback').extract_tb(e.__traceback__)[-1].lineno)
   if retry==5:raise
   time.sleep(20*(retry+1))
