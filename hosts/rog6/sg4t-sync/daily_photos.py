"""Append-only backup after the initial copy. No WD writes or target deletes."""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import sqlite3
import subprocess
import tempfile
import time
from smb.smb_structs import OperationFailure

import copy_photos as cp
from remote import share

if not __debug__:
    raise RuntimeError("Run without -O so transfer checks remain enabled")

def selected(path):
    return bool(re.fullmatch(r'(erik|jaz|rio)/(?:[0-9]{4}|Okänt år)/[^./][^/]*', path)
                and not re.search(r'messenger|screen.?shot|skärmavbild|skärmdump|[?*:"<>|\\\x00-\x1f]', path, re.I))

def source_list():
    raw = subprocess.check_output([
        str(Path.home()/'rog-immich/rclone/bin/rclone'), 'lsjson',
        ':smb,host=192.168.1.16,user=guest:media/Foton', '--config', '/dev/null',
        '-R', '--files-only', '--no-mimetype', '--checkers', '2'
    ], stderr=subprocess.DEVNULL, timeout=600)
    rows = [r for r in json.loads(raw) if selected(r['Path'])]
    if not rows or len(set(r['Path'].casefold() for r in rows)) != len(rows):
        raise ValueError('Empty or ambiguous WD listing')
    return rows

def note(state, **values):
    temp = Path('progress.tmp')
    temp.write_text(json.dumps(dict(state=state, t=int(time.time()), **values)))
    temp.replace('progress.json')

def ensure_dirs(client, path):
    parent = '/'
    for name in PurePosixPath(path).parent.parts[1:]:
        dirs = {x.filename for x in client.listPath(share, parent) if x.isDirectory}
        parent = parent.rstrip('/') + '/' + name
        if name not in dirs:
            client.createDirectory(share, parent)

def archive_path(path, sha):
    # The original stays at its current path. Versions are content-addressed.
    return '/Foton/.versions/' + sha + '/' + path

def save(client, path, data, size, sha):
    ensure_dirs(client, path)
    names = {f.filename.casefold() for f in client.listPath(share, str(PurePosixPath(path).parent))}
    if PurePosixPath(path).name.casefold() not in names:
        tmp = '/Foton/.rog-' + secrets.token_hex(16) + '.part'
        data.seek(0)
        cp.send(client, tmp, data, size)
        cp.verify(client, tmp, size, sha)
        with contextlib.closing(cp.target()) as current:
            current.rename(share, tmp, path, timeout=60)
            assert current.getAttributes(share, path).file_size == size
    else:
        cp.verify(client, path, size, sha)

def process(row, old, target_size, wd, usb):
    path, size, stamp = row['Path'], row['Size'], row['ModTime']
    dst = '/Foton/' + path
    if size <= 0:
        raise ValueError('Empty media')
    if old and old[:2] == (size, stamp):
        if old[3] == dst and target_size == size:
            return None
        if old[3] != dst:
            try:
                if usb.getAttributes(share, old[3]).file_size == size:
                    return None
            except OperationFailure:
                pass
    with tempfile.SpooledTemporaryFile(max_size=8388608, dir='.') as f:
        wd.retrieveFile('media', dst, f, timeout=120)
        if f.tell() != size:
            raise OSError('Source changed')
        f.seek(0)
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
        if target_size == size:
            try:
                cp.verify(usb, dst, size, digest)
                return (digest, dst, 'matched')
            except AssertionError:
                pass
        new = dst if target_size is None else archive_path(path, digest)
        with contextlib.closing(cp.target()) as current:
            save(current, new, f, size, digest)
        return (digest, new, 'added' if new == dst else 'versioned')

def observe_wd(action):
    try:
        result = action()
    except Exception:
        wd_status(False)
        raise
    wd_status(True)
    return result

def wd_status(ok):
    tmp = Path('wd-status.tmp')
    tmp.write_text(json.dumps(dict(ok=ok, t=int(time.time()))))
    tmp.replace('wd-status.json')

def run():
    rows = observe_wd(source_list)
    with contextlib.closing(cp.target()) as client:
        existing = cp.inventory(client)
    db = sqlite3.connect('photos.sqlite')
    db.execute('CREATE TABLE IF NOT EXISTS copies(path TEXT PRIMARY KEY, size INTEGER, stamp TEXT, digest TEXT, dst TEXT)')
    n = db.execute('SELECT count(*) FROM copies').fetchone()[0]
    if n and len(rows) < n * 0.9:
        raise ValueError('Unexpected fall in source file count')
    if not n and Path('verified.jsonl').exists() and Path('wd.json').exists():
        # Reuse successful readbacks only for the exact initial WD snapshot.
        baseline = {x['Path']: x for x in json.loads(Path('wd.json').read_text())}
        with db, open('verified.jsonl') as records:
            for line in records:
                key, size, digest = json.loads(line)
                if selected(key) and existing.get(key)==size and baseline.get(key,{}).get('Size')==size:
                    db.execute('INSERT OR IGNORE INTO copies VALUES(?,?,?,?,?)',
                               (key,size,baseline[key]['ModTime'],digest,'/Foton/'+key))
    state = dict(total=len(rows), checked=0, matched=0, added=0, versioned=0, errors=0)
    # Copy missing paths first. A baseline comparison can take several hours.
    rows.sort(key=lambda r: r['Path'] in existing)
    with contextlib.ExitStack() as stack:
        refresh = 0
        for row in rows:
            if Path('pause').exists():
                note('paused', **state)
                return False
            if time.monotonic() >= refresh:
                stack.close()
                wd = stack.enter_context(contextlib.closing(observe_wd(cp.source)))
                usb = stack.enter_context(contextlib.closing(cp.target()))
                refresh = time.monotonic() + 90
            path = row['Path']
            old = db.execute('SELECT size,stamp,digest,dst FROM copies WHERE path=?',(path,)).fetchone()
            try:
                result = process(row, old, existing.get(path), wd, usb)
                if result:
                    sha, dst, kind = result
                    with db:
                        db.execute('INSERT OR REPLACE INTO copies VALUES(?,?,?,?,?)',
                                   (path,row['Size'],row['ModTime'],sha,dst))
                    state[kind] += 1
                state['checked'] += 1
            except Exception as exc:
                cp.log('item error', type(exc).__name__)
                state['errors'] += 1
                refresh = 0
                if state['errors'] >= 5:
                    break
            if (state['checked'] + state['errors']) % 25 == 0:
                note('checking', **state)
    db.close()
    if state['errors']:
        note('incomplete', **state)
        return False
    note('complete', **state)
    Path('last-complete').write_text(str(int(time.time())))
    return True

def main():
    lock = open('daily.pid','a+')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    lock.truncate(0)
    lock.write(str(os.getpid()))
    lock.flush()
    while True:
        try:
            if Path('pause').exists():
                note('paused')
                time.sleep(120)
                continue
            if Path('last-complete').exists() and Path('last-complete').stat().st_mtime >= (time.time()-7200)//86400*86400+7200:
                time.sleep(600)
                continue
            with open('copy.lock','a') as gate:
                try:
                    fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    note('waiting')
                    time.sleep(120)
                    continue
                note('inventory')
                complete = run()
            time.sleep(600 if complete else 1800)
        except Exception as exc:
            note('error', error=type(exc).__name__)
            time.sleep(1800)

if __name__ == '__main__':
    main()
