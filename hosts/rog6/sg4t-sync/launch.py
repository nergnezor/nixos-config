import os,subprocess
os.umask(0o077)
with open('copy.log','a') as f:
 p=subprocess.Popen(['./py/bin/python3','-u','copy_photos.py'],stdin=subprocess.DEVNULL,stdout=f,stderr=f,start_new_session=True)
 print(p.pid)
