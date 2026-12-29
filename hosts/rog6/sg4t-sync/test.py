from remote import *
import secrets,time
c=connect()
assert marker(c)==open('disk.sha').read()
p='/Foton/.rog-test-'+secrets.token_hex(12)
data=secrets.token_bytes(1048576)
t=time.monotonic()
c.storeFile(share,p,io.BytesIO(data))
print('write',time.monotonic()-t)
c.rename(share,p,p+'.check')
t=time.monotonic()
f=io.BytesIO()
c.retrieveFile(share,p+'.check',f)
assert f.getvalue()==data
print('read',time.monotonic()-t)
c.deleteFiles(share,p+'.check')
smb_structs.SUPPORT_SMB2=True
w=SMBConnection('guest','','ROG6','WD',is_direct_tcp=True)
assert w.connect('192.168.1.16',445)
print('wd',w.isUsingSMB2,len(w.listPath('media','/Foton')))
