"""Read-only local access to Medier statistics for the ROG home screen."""
import base64
import functools
import urllib.request
import uuid
import hmac
import json
import os
import socket
import sqlite3
from pathlib import Path

from rogstatus import history, encoding, using_mediacodec, recent, live_encoding

WINDOWS = (900, 3600, 21600, 86400)


def jellyfin(path, timeout):
    token = Path('jf.key').read_text().strip()
    auth = 'MediaBrowser Client="Status", Device="ROG", DeviceId="rog-local-status", Version="1.0", Token="'+token+'"'
    request = urllib.request.Request('http://127.0.0.1:8096/'+path, headers={'Authorization': auth})
    return urllib.request.urlopen(request, timeout=timeout)


@functools.lru_cache(maxsize=4)
def artwork(item_id, kind):
    path = f'Items/{uuid.UUID(item_id).hex}/Images/{kind}?maxWidth=240&maxHeight=150&quality=80&format=jpg'
    with jellyfin(path, 2) as response:
        image = response.read(32769)
    if len(image) <= 32768:
        return base64.b64encode(image).decode()


def playing(sessions):
    candidates = [s for s in sessions if s.get('NowPlayingItem')]
    if not candidates:
        return None
    session = min(candidates, key=lambda s: bool((s.get('PlayState') or {}).get('IsPaused')))
    item = session['NowPlayingItem']
    state = session.get('PlayState') or {}
    title = ' · '.join(filter(None, (item.get('SeriesName'), item.get('Name'))))
    info = dict(title=title[:160], paused=bool(state.get('IsPaused')),
                position=(state.get('PositionTicks') or 0)//10000000,
                duration=(item.get('RunTimeTicks') or 0)//10000000)
    tags = item.get('ImageTags') or {}
    kind = next((name for name in ('Thumb', 'Backdrop', 'Primary')
                 if name in tags or (name == 'Backdrop' and item.get('BackdropImageTags'))), 'Primary')
    try:
        info['image'] = artwork(item.get('Id') or '', kind)
    except (OSError, ValueError):
        pass
    return info


def report(seconds):
    data = history(seconds)
    try:
        with jellyfin('Sessions', 3) as response:
            sessions = json.load(response)
        rows = encoding(sessions)
        if len(rows) == 1 and rows[0]['video']:
            rows[0]['mediaCodec'] = using_mediacodec()
        data['encoding'] = rows
        data['playing'] = playing(sessions)
    except (OSError, ValueError):
        data['encoding'] = None
    return json.dumps(data).encode()


def response_for(code):
    # The installed native launcher uses 0–3. WebView uses 4–10.
    if code < len(WINDOWS):
        return report(WINDOWS[code])
    if code == 4:
        return Path('status.html').read_bytes()
    if code == 5:
        return json.dumps(recent()).encode()
    if code == 6:
        return json.dumps(live_encoding(True)).encode()
    return json.dumps(history(WINDOWS[code - 7])).encode()


def serve():
    key = bytes.fromhex(Path('home.key').read_text().strip())
    if len(key) != 32:
        raise ValueError('Missing home key')
    with socket.create_server(('127.0.0.1', 18464)) as server:
        while True:
            client, _ = server.accept()
            with client:
                try:
                    client.settimeout(4)
                    # A fresh challenge binds the request to this connection and time range.
                    nonce = os.urandom(32)
                    client.sendall(nonce)
                    with client.makefile('rb') as stream:
                        request = stream.read(33)
                    if len(request) != 33 or request[0] >= 7 + len(WINDOWS):
                        continue
                    signature = hmac.digest(key, nonce + request[:1], 'sha256')
                    if hmac.compare_digest(signature, request[1:]):
                        client.sendall(response_for(request[0]))
                except (OSError, ValueError, sqlite3.Error):
                    continue


if __name__ == '__main__':
    serve()
