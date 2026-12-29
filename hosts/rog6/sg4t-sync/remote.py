from smb.SMBConnection import SMBConnection
from smb import smb_structs
import io,hashlib
from pathlib import Path
share=Path(__file__).with_name('share.local').read_text().strip()
def connect():
 smb_structs.SUPPORT_SMB2=False
 c=SMBConnection('guest','','ROG6','HN8255WS',is_direct_tcp=True)
 assert c.connect('192.168.1.1',445,timeout=10)
 return c
def marker(c):
 b=io.BytesIO()
 c.retrieveFile(share,'/.foton-disk-id',b)
 assert len(b.getvalue())==37
 return hashlib.sha256(b.getvalue()).hexdigest()
if __name__=='__main__':
 c=connect()
 print(c.sock.getsockname()[0],len(c.listPath(share,'/Foton')),len(marker(c)))
