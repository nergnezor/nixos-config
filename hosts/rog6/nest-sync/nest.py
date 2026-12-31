"""Private, local Google Home event export for ROG 6."""
from pathlib import Path
import datetime as dt, fcntl, hashlib, json, os, re, socket, sqlite3, struct
import subprocess as sp, tempfile, time, sys, shutil
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent
HOME=Path.home()
ADB=HOME/'.local/bin/adb'
PROBE=(HOME/'rog-services/hw/ffprobe.real').resolve()
RC=[HOME/'rog-immich/rclone/bin/rclone','--config',HOME/'rog-services/wd.conf',
    '--contimeout','12s','--timeout','45s','--retries','2']
PKG='com.google.android.apps.chromecast.app'
MEDIA='content://media/external/video/media'
CAMERAS={'Kamera':'Gardsplan','Ringklocka':'Ringklocka'}
class Stop(Exception):pass

def run(*args,timeout=12,out=sp.PIPE):
    return sp.run(args,timeout=timeout,stdout=out,stderr=sp.DEVNULL,check=True).stdout

def ports():
    for line in run(ADB,'devices','-l').decode().splitlines():
        m=re.match(r'127\.0\.0\.1:(\d+)\s+device .*model:ASUS_AI2201_C',line)
        if m:yield int(m[1])
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.settimeout(2)
        q=b'_adb-tls-connect._tcp.local'
        q=b''.join(bytes([len(a)])+a for a in q.split(b'.'))
        s.sendto(struct.pack('!6H',0,0,1,0,0,0)+q+b'\0\0\x0c\x80\x01',('224.0.0.251',5353))
        end=time.monotonic()+3
        while time.monotonic()<end:
            try:b,addr=s.recvfrom(8192)
            except TimeoutError:return
            if b'_adb-tls-connect' not in b:continue
            try:
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as test:test.bind((addr[0],0))
            except OSError:continue
            for m in re.finditer(rb'\x00\x21[\x80\x00]\x01',b):
                port=int.from_bytes(b[m.start()+14:m.start()+16],'big')
                if port>=1024:yield port

def connect():
    global adb
    for port in ports():
        target='127.0.0.1:'+str(port)
        adb=[ADB,'-s',target]
        try:
            run(ADB,'connect',target,timeout=6)
            if shell('getprop ro.product.model')=='ASUS_AI2201_C':return
        except (sp.SubprocessError,OSError):pass
    raise Stop('adb')

def shell(cmd):
    return run(*adb,'shell',cmd).decode().strip()

def focus():
    return shell('dumpsys window | grep mCurrentFocus | head -1')

def guard():
    if PKG+'/' not in focus():raise Stop('foreground')

def ui():
    for _ in range(2):
        b=run(*adb,'exec-out','uiautomator','dump','/dev/tty',timeout=15)
        if b'<?xml' not in b or b'</hierarchy>' not in b:continue
        root=ET.fromstring(b[b.index(b'<?xml'):b.index(b'</hierarchy>')+12])
        items=[]
        for n in root.iter('node'):
            if n.get('package')!=PKG:continue
            bounds=tuple(map(int,re.findall('[0-9]+',n.get('bounds',''))))
            if len(bounds)!=4:continue
            for t in (n.get('text'),n.get('content-desc')):
                if t:items.append((t.strip(),bounds,n.get('clickable')=='true'))
        if items:return items
    raise Stop('screen')

def tap(box):
    guard()
    x,y,a,b=box
    shell(f'input tap {(x+a)//2} {(y+b)//2}')
    time.sleep(.45)

def choose(items,name,click=True):
    for text,box,can in items:
        if text==name and (can or not click):tap(box);return
    raise Stop('control')

def key_back():
    guard()
    shell('input keyevent KEYCODE_BACK')
    time.sleep(.5)

def downloads():
    rows=shell(f"""content query --uri {MEDIA} --projection _id:_size:_display_name --where "owner_package_name='{PKG}' AND is_pending=0" """)
    result={}
    for line in rows.splitlines():
        m=re.search(r'_id=(\d+), _size=(\d+), _display_name=(Kamera|Ringklocka) .*?(\d{4}-\d\d-\d\d) (\d\d-\d\d-\d\d)(?: \(\d+\))?\.mp4$',line)
        if m and int(m[2]):result[m[3]+'/'+m[4]+'_'+m[5]]=(int(m[1]),int(m[2]))
    return result

def known(k):
    return db.execute('SELECT 1 FROM clips WHERE k=?',(k,)).fetchone() is not None

def queue(k,info):
    with db:db.execute('INSERT OR IGNORE INTO clips(k,media,size) VALUES(?,?,?)',(k,*info))

def archive(k,mid,size):
    cam,stamp=k.split('/')
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        path=Path(folder)/'clip.mp4'
        with path.open('wb') as f:run(*adb,'exec-out','content','read','--uri',MEDIA+'/'+str(mid),timeout=90,out=f)
        if path.stat().st_size!=size or downloads().get(k)!=(mid,size):raise Stop('size')
        meta=json.loads(run(PROBE,'-v','error','-select_streams','v:0','-show_entries','stream=codec_name:format=duration','-of','json',path))
        if not meta.get('streams') or not float(meta['format']['duration'])>0:raise Stop('video')
        with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        dest='backup:Nest/'+stamp[:10]+'/'+CAMERAS[cam]+'/'+stamp+'.mp4'
        run(*RC,'copyto','--immutable',path,dest,timeout=180)
        with tempfile.TemporaryFile(dir=ROOT) as check:
            run(*RC,'cat',dest,timeout=180,out=check)
            check.seek(0)
            if hashlib.file_digest(check,'sha256').hexdigest()!=digest:raise Stop('checksum')
        with db:db.execute('UPDATE clips SET sha=?,saved=? WHERE k=?',(digest,int(time.time()),k))

def clock():
    return dt.datetime.strptime(shell('date +%Y%m%d%H%M%S'),'%Y%m%d%H%M%S')

def stamp(now,hm):
    at=dt.datetime.combine(now.date(),dt.time.fromisoformat(hm))
    if at>now+dt.timedelta(minutes=1):at-=dt.timedelta(days=1)
    return at

def events(items):
    result=[]
    for text,box,can in items:
        m=re.match(r'Händelse\. .+?\. (\d\d:\d\d) · (.+)',text)
        if m and can and box[3]-box[1]>75:result.append((text,m[1],box))
    return result

def export(cam,hm,now):
    items=ui()
    if not any('händelseuppspelning, '+hm in t for t,_,_ in items):raise Stop('playback')
    choose(items,'Fler kontroller')
    choose(ui(),'Spara klipp')
    items=ui()
    start=re.search(r'Händelsens starttid:\s*(\d\d:\d\d:\d\d)',' '.join(t for t,_,_ in items))
    if not start or start[1][:5]!=hm or not any(t=='Hela händelsen' for t,_,_ in items):
        raise Stop('event-time')
    key=cam+'/'+stamp(now,start[1]).strftime('%Y-%m-%d_%H-%M-%S')
    if known(key):
        key_back()
        return
    existing=downloads()
    if key in existing:
        queue(key,existing[key])
        key_back()
        return
    choose(items,'Spara på enhet')
    for _ in range(15):
        time.sleep(1)
        file=downloads().get(key)
        if file:
            queue(key,file)
            return
    raise Stop('download')

def camera(cam,deadline):
    shell('am start -n '+PKG+'/.DiscoveryActivity')
    time.sleep(1.3)
    items=ui()
    if any(t=='Hem' and can for t,_,can in items):
        choose(items,'Hem')
        items=ui()
    if not any(t.startswith(cam+',') and can for t,_,can in items):
        choose(items,'Kameror',False)
        time.sleep(1)
        items=ui()
    for t,box,can in items:
        if can and t.startswith(cam+',') and 'Live' in t:
            tap(box);break
    else:raise Stop('camera')
    time.sleep(1)
    now=clock()
    seen=set()
    for _ in range(36):
        if time.monotonic()>deadline:raise Stop('backlog')
        items=ui()
        if not any(t=='Visar händelselista' for t,_,_ in items):raise Stop('timeline')
        rows=events(items)
        if not rows:
            if any('historik' in t.lower() or 'inga händelser' in t.lower() for t,_,_ in items):break
            raise Stop('empty')
        sig=tuple((t,b) for t,_,b in rows)
        if sig in seen:break
        seen.add(sig)
        counts={}
        pending=[]
        for text,hm,box in rows:
            at=stamp(now,hm)
            if now-at>dt.timedelta(hours=3,minutes=1):continue
            base=cam+'/'+at.strftime('%Y-%m-%d_%H-%M')
            counts[base]=counts.get(base,0)+1
            if db.execute('SELECT count(*) FROM clips WHERE k GLOB ?',(base+'-*',)).fetchone()[0]<counts[base]:
                pending.append((hm,box))
        if pending:
            hm,box=pending[-1]
            tap(box)
            export(cam,hm,now)
            seen.discard(sig)
            continue
        if any('Slut på videohistorik' in t for t,_,_ in items):break
        if now-stamp(now,rows[-1][1])>dt.timedelta(hours=3,minutes=1):break
        x,y,a,b=rows[-1][2]
        guard()
        shell(f'input swipe {(x+a)//2} {b-25} {(x+a)//2} {max(230,b-470)} 550')
        time.sleep(.5)
    else:raise Stop('backlog')
    key_back()

def cycle():
    connect()
    if shutil.disk_usage(ROOT).free<10*1024**3:raise Stop('space')
    for k,file in downloads().items():
        if not known(k):queue(k,file)
    if 'mWakefulness=Asleep' not in shell('dumpsys power | grep mWakefulness='):raise Stop('busy')
    shell('input keyevent KEYCODE_WAKEUP')
    time.sleep(.9)
    errors=[]
    try:
        # Resume our own unfinished export only after an interrupted run.
        if (ROOT/'active').exists() and PKG+'/' in focus():
            shell('input keyevent KEYCODE_HOME')
            time.sleep(.8)
        if 'se.nerg.roghem/' not in focus():raise Stop('busy')
        (ROOT/'active').touch()
        for cam in CAMERAS:
            try:camera(cam,time.monotonic()+240)
            except Exception as exc:
                errors.append(str(exc) if isinstance(exc,Stop) else type(exc).__name__)
                if PKG+'/' in focus():shell('input keyevent KEYCODE_BACK')
            if PKG+'/' in focus():shell('input keyevent KEYCODE_HOME')
            time.sleep(.6)
            if 'se.nerg.roghem/' not in focus():raise Stop('busy')
    finally:
        if PKG+'/' in focus():shell('input keyevent KEYCODE_HOME');time.sleep(.6)
        if 'se.nerg.roghem/' in focus():
            shell('input keyevent KEYCODE_SLEEP')
            (ROOT/'active').unlink(missing_ok=True)
    return errors

def init():
    global db
    os.umask(0o077)
    db=sqlite3.connect(ROOT/'events.sqlite')
    db.execute('CREATE TABLE IF NOT EXISTS clips(k TEXT PRIMARY KEY,media INTEGER,size INTEGER,sha TEXT,saved INTEGER)')
    return db

def status(state):
    total,pending=db.execute('SELECT count(*),count(*)-count(saved) FROM clips').fetchone()
    now=int(time.time())
    try:old=json.loads((ROOT/'status.json').read_text())
    except (OSError,ValueError):old={}
    data=dict(t=now,state=state,total=total,pending=pending,
              success=now if state=='ok' else old.get('success',0),
              started=old.get('started',now))
    path=ROOT/'status.tmp'
    path.write_text(json.dumps(data))
    path.replace(ROOT/'status.json')
    print(data,flush=True)

def main():
    init()
    lock=(ROOT/'worker.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:return
    (ROOT/'nest.pid').write_text(str(os.getpid()))
    if '--once' not in sys.argv and (ROOT/'status.json').exists():
        old=json.loads((ROOT/'status.json').read_text())
        if old.get('state')=='ok':time.sleep(max(0,min(1800,old['t']+1800-time.time())))
    while True:
        errors=[]
        try:
            status('checking')
            errors=cycle()
        except Exception as exc:errors.append(str(exc) if isinstance(exc,Stop) else type(exc).__name__)
        if 'adb' not in errors and 'space' not in errors:
            for row in db.execute('SELECT k,media,size FROM clips WHERE saved IS NULL ORDER BY k').fetchall():
                try:archive(*row)
                except Exception as exc:
                    errors.append('archive')
                    if len(errors)>=4:break
        status(','.join(errors) or 'ok')
        if '--once' in sys.argv:return
        time.sleep(120 if 'adb' in errors else 300 if errors else 1800)

if __name__=='__main__':main()
