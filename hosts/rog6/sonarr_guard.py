"""Ignore only stalled Sonarr duplicates backed by the same WD hardlinks."""
import ctypes as ct
import fcntl
import json
import os
from pathlib import Path
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict

ROOT = Path(__file__).resolve().parent
WD = ROOT / 'WD'


def api(path, method='GET'):
    key = ET.parse(ROOT / 'migration/Sonarr-data/config.xml').findtext('ApiKey')
    req = urllib.request.Request('http://127.0.0.1:18989/api/v3/' + path,
                                 headers={'X-Api-Key': key}, method=method)
    with urllib.request.urlopen(req, timeout=15) as response:
        if method == 'GET':
            return json.load(response)


def candidates():
    page = api('queue?pageSize=1000&includeUnknownSeriesItems=true')
    if len(page['records']) != page['totalRecords']:
        return {}
    groups = defaultdict(list)
    for row in page['records']:
        if row.get('downloadId'):
            groups[row['downloadId']].append(row)
    result = {}
    for download, rows in groups.items():
        if not all(r.get('seriesId') and r.get('episodeId') and
                   r.get('status') == 'completed' and
                   r.get('trackedDownloadState') in ('importBlocked', 'importPending')
                   for r in rows):
            continue
        if len({r['seriesId'] for r in rows}) != 1:
            continue
        entries = tuple(sorted((r['episodeId'], r['id']) for r in rows))
        result[download, rows[0]['seriesId'], entries] = rows[0]['id']
    return result


def same_files(pairs):
    smb = ct.CDLL(str(ROOT / 'wd-live.so'))
    smb.smb2_init_context.restype = ct.c_void_p
    ctx = ct.c_void_p(smb.smb2_init_context())
    if not ctx:
        return False
    try:
        if smb.smb2_connect_share(ctx, b'192.168.1.16', b'media', b'guest'):
            return False
        def inode(path, size):
            buf = (ct.c_uint64 * 32)()
            if smb.smb2_stat(ctx, str(path).encode(), buf) or buf[0] >> 32 < 2 or buf[2] != size:
                return None
            return buf[1]
        for src, dst, size in pairs:
            number = inode(src, size)
            if not number or number != inode(dst, size):
                return False
        return bool(pairs)
    finally:
        smb.smb2_destroy_context(ctx)


def verified(download, series, entries):
    history = [h for h in api(f'history/series?seriesId={series}')
               if h.get('downloadId') == download]
    episodes = {e for e, _ in entries}
    grabbed = {h['episodeId'] for h in history if h['eventType'] == 'grabbed'}
    if not episodes or not episodes <= grabbed:
        return False
    current = {e['id']: e['episodeFileId'] for e in api(f'episode?seriesId={series}') if e['hasFile']}
    files = {f['id']: f for f in api(f'episodefile?seriesId={series}')}
    pairs = set()
    for episode in grabbed:
        file = files.get(current.get(episode))
        if not file or file['size'] <= 0:
            return False
        data = next((h['data'] for h in history if h['eventType'] == 'downloadFolderImported'
                     and h['episodeId'] == episode and str(h['data'].get('fileId')) == str(file['id'])), None)
        if not data or data['importedPath'] != file['path']:
            return False
        src = Path(data['droppedPath']).relative_to(WD)
        dst = Path(file['path']).relative_to(WD)
        if src.parts[:2] != ('download', 'tv') or dst.parts[:1] != ('tv',) or '..' in src.parts + dst.parts:
            return False
        pairs.add((src, dst, file['size']))
    return same_files(pairs)


def check(seen):
    now = time.monotonic()
    waiting = {}
    for key, row in candidates().items():
        since = seen.get(key, now)
        waiting[key] = since
        if now - since < 600 or not verified(*key):
            continue
        if candidates().get(key) == row:
            api(f'queue/{row}?removeFromClient=false&blocklist=false&skipRedownload=true&changeCategory=false', 'DELETE')
            print(time.strftime('%F %T'), 'ignored verified duplicate, series', key[1], flush=True)
            del waiting[key]
    return waiting


if __name__ == '__main__':
    lock = open(ROOT / 'sonarr-guard.pid', 'a+')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    lock.truncate(0)
    lock.write(str(os.getpid()))
    lock.flush()
    seen = {}
    while True:
        try:
            seen = check(seen)
        except Exception as exc:
            seen = {}
            print(time.strftime('%F %T'), type(exc).__name__, flush=True)
        time.sleep(120)
