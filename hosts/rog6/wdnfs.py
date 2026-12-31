"""Read-only WD client for libnfs 5 on 64-bit Nix-on-Droid."""
from pathlib import Path
import ctypes as C
import os, stat, contextlib, errno
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parent
P=C.c_void_p
U=C.c_uint64
I=C.c_uint32
class Entry(C.Structure):
    _fields_=[('next',P),('name',C.c_char_p),('ino',U),('kind',I),('mode',I),('size',U),
              ('times',C.c_long*6),('ids',I*3),('devs',U*5),('nanos',I*3)]
def check(code):
    if code<0: raise OSError(-code,'NFS request failed')
    return code

def relative(path):
    parts=path.split('/')
    if any(p in ('','.','..') or '\x00' in p for p in parts):raise ValueError('invalid path')
    return parts

class ReadMeter:
    """One local counter per HTTP reader. Never store paths or media names."""
    def __init__(self, port):
        import mmap, threading, struct
        self.lock=threading.Lock()
        self.record=struct.Struct('<QQQ')
        with (ROOT/('reads-%d.bin'%port)).open('w+b') as f:
            f.truncate(self.record.size)
            self.data=mmap.mmap(f.fileno(),self.record.size)
        self.total=0
        self.add(0)

    def add(self,n):
        import time
        with self.lock:
            self.total+=n
            self.record.pack_into(self.data,0,os.getpid(),self.total,int(time.time()) if n else 0)


class Client:
    meter=None
    def __init__(self):
        self.lib=L=C.CDLL(str(ROOT/'libnfs/lib/libnfs.so.14'))
        L.nfs_init_context.restype=P
        L.nfs_readdir.restype=C.POINTER(Entry)
        self.ctx=c=P(L.nfs_init_context())
        if not c:raise MemoryError()
        L.nfs_set_timeout(c,10000)
        L.nfs_set_autoreconnect(c,0)
        L.nfs_set_dircache(c,0)
        try:check(L.nfs_mount(c,b'192.168.1.16',b'/mnt/HD/HD_a2/media'))
        except Exception:
            self.close()
            raise
    def close(self):
        if self.ctx:
            self.lib.nfs_destroy_context(self.ctx)
            self.ctx=None
    def directory(self,path):
        name=b''
        for part in relative(path):
            name+=b'/'+part.encode()
            info=(U*17)()
            check(self.lib.nfs_lstat64(self.ctx,name,info))
            if not stat.S_ISDIR(info[2]):raise NotADirectoryError()
        return name

    @contextlib.contextmanager
    def file(self,path):
        parts=relative(path)
        name=self.directory('/'.join(parts[:-1]))+b'/'+parts[-1].encode()
        info=(U*17)()
        check(self.lib.nfs_lstat64(self.ctx,name,info))
        if not stat.S_ISREG(info[2]):raise FileNotFoundError()
        fh=P()
        check(self.lib.nfs_open(self.ctx,name,os.O_RDONLY,C.byref(fh)))
        try:
            check(self.lib.nfs_fstat64(self.ctx,fh,info))
            yield fh,info[7],info[11]
        finally:self.lib.nfs_close(self.ctx,fh)

    def transfer(self,fh,out,start,size):
        buf=C.create_string_buffer(1024*1024)
        while size:
            n=check(self.lib.nfs_pread(self.ctx,fh,U(start),U(min(len(buf),size)),buf))
            if not n:raise OSError('short NFS read')
            if self.meter is not None:self.meter.add(n)
            out.write(memoryview(buf)[:n])
            start+=n
            size-=n

    def retrieveFile(self,share,path,out,timeout=120):
        if share!='media' or not path.startswith('/Foton/'):raise ValueError()
        with self.file(path[1:]) as (fh,size,_):
            self.transfer(fh,out,0,size)

    def inventory(self,root):
        base=self.directory(root)
        todo=['']
        while todo:
            parent=todo.pop()
            handle=P()
            check(self.lib.nfs_opendir(self.ctx,base+b'/'+parent.encode(),C.byref(handle)))
            try:
                while item:=self.lib.nfs_readdir(self.ctx,handle):
                    v=item.contents
                    if v.name in (b'.',b'..'):continue
                    name=v.name.decode()
                    path=parent+name
                    if v.kind==2:todo.append(path+'/')
                    elif v.kind==1:
                        stamp=datetime.fromtimestamp(v.times[2],timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
                        ns=v.nanos[1]
                        stamp+='.%03d'%(ns//1000000)
                        yield dict(Path=path,Name=name,Size=v.size,IsDir=False,ModTime=stamp+'Z')
                    elif v.kind==0:raise OSError('missing NFS attributes')
            finally:self.lib.nfs_closedir(self.ctx,handle)

def listing(root):
    with contextlib.closing(Client()) as client:
        return list(client.inventory(root))

def span(value,n):
    import re
    if not value:return 0,n
    m=re.fullmatch(r'bytes=(\d*)-(\d*)',value)
    if not m:raise ValueError()
    a,b=m.groups()
    if not a:
        start,end=max(0,n-int(b)),n
    else:
        start,end=int(a),min(n,int(b)+1) if b else n
    if start>=end:raise ValueError()
    return start,end

def serve(folder,port):
    import base64,hmac,mimetypes
    from urllib.parse import unquote
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    if folder in ('film','tv'):
        prefix='/'+(ROOT/'media.key').read_text().strip()+'/'
        if len(prefix)!=50:raise ValueError()
        auth=None
    elif folder in ('Foton/erik','Foton/jaz'):
        prefix='/'
        password=os.environ.pop('RCLONE_PASS')
        if len(password)!=64:raise ValueError()
        auth=b'Basic '+base64.b64encode(('local:'+password).encode())
    else:raise ValueError()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_HEAD(self):self.do_GET()
        def do_GET(self):
            if auth and not hmac.compare_digest(self.headers.get('Authorization','').encode(),auth):
                self.send_response(401)
                self.send_header('WWW-Authenticate','Basic realm="WD"')
                self.end_headers()
                return
            if not self.path.startswith(prefix):return self.send_error(404)
            sent=False
            try:
                path=unquote(self.path[len(prefix):].split('?',1)[0],errors='strict')
                relative(path)
                with contextlib.closing(Client()) as client, client.file(folder+'/'+path) as (fh,n,mtime):
                    r=self.headers.get('Range')
                    try:start,end=span(r,n)
                    except ValueError:
                        self.send_response(416)
                        self.send_header('Content-Range',f'bytes */{n}')
                        self.end_headers()
                        return
                    self.send_response(206 if r else 200)
                    self.send_header('Content-Length',str(end-start))
                    self.send_header('Content-Type',mimetypes.guess_type(path)[0] or 'application/octet-stream')
                    self.send_header('Last-Modified',self.date_time_string(mtime))
                    self.send_header('Accept-Ranges','bytes')
                    if r:self.send_header('Content-Range',f'bytes {start}-{end-1}/{n}')
                    sent=True
                    self.end_headers()
                    if self.command=='GET':client.transfer(fh,self.wfile,start,end-start)
            except (BrokenPipeError,ConnectionResetError):pass
            except (ValueError,FileNotFoundError,NotADirectoryError,PermissionError):
                if not sent:self.send_error(404)
            except OSError as exc:
                print('NFS read error',exc.errno,flush=True)
                if not sent:self.send_error(503)
    with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
        try: Client.meter=ReadMeter(port)
        except OSError: print('Read meter unavailable',flush=True)
        server.serve_forever()

if __name__=='__main__':
    import sys
    serve(sys.argv[1],int(sys.argv[2]))
