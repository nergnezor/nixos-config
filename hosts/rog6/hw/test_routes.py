import runpy,subprocess
from unittest.mock import patch
import json
from pathlib import Path
w=runpy.run_path(str(Path(__file__).with_name('ffmpeg')))
route=w['convert']
route.__globals__['log'] = lambda message: None
cache=str(w['CACHE'])
src='http://127.0.0.1:19851/some/film'
vf='setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,scale=1280:720,format=yuv420p'
args=['-i',src,'-codec:v:0','libx264','-maxrate','4000000','-f','hls','-vf',vf,'-force_key_frames:0','expr:gte(t,n_forced*3)','-hls_segment_type','mpegts','-hls_segment_filename',cache+'/s%d.ts',cache+'/test.m3u8']
def probe(**changes):
    video=dict(codec_name='hevc',pix_fmt='yuv420p',color_transfer='bt709',width=3840,height=2160)
    video.update(changes)
    return subprocess.CompletedProcess([],0,json.dumps(dict(streams=[video])))
with patch('subprocess.run') as ffprobe:
    for old,new in [(src,'http://other:19851/film'),('libx264','copy'),('mpegts','bad'),(vf,'subtitles=movie,format=yuv420p'),(args[-1],'/tmp/output.m3u8'),('-force_key_frames:0','-unused')]:
        assert not route([new if arg==old else arg for arg in args])
    assert not route([]) and not route(['-version'])
    ffprobe.assert_not_called()
    for change in (dict(pix_fmt='yuv420p10le'),dict(color_transfer='smpte2084'),dict(width=4096),dict(codec_name='unknown')):
        ffprobe.return_value=probe(**change)
        assert not route(args)
    for codec in ('hevc','h264'):
        ffprobe.return_value=probe(codec_name=codec)
        result=route(args)[0]
        assert codec+'_mediacodec' in result and 'h264_mediacodec' in result and 'libx264' not in result
    ffprobe.side_effect=[subprocess.CalledProcessError(1,[]),probe()]
    assert route(args)[1]=='hevc'
print('routes OK')
hdr_filter=(r'setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc,'
            r'scale=trunc(min(max(iw\,ih*a)\,1920)/2)*2:trunc(ow/a/2)*2,'
            'tonemapx=tonemap=bt2390:desat=0:peak=100:t=bt709:m=bt709:p=bt709:format=yuv420p')
hdr=[hdr_filter if x==vf else x for x in args]
with patch('subprocess.run') as ffprobe:
    def pq(**kw):
        return probe(**(dict(pix_fmt='yuv420p10le',color_transfer='smpte2084',
                             color_space='bt2020nc',color_primaries='bt2020')|kw))
    ffprobe.return_value=pq()
    result=route(hdr)[0]
    assert 'hevc_mediacodec' in result and 'h264_mediacodec' in result
    assert 'tonemapx=' in result[result.index('-vf')+1]
    assert not route(args)
    for invalid in ['3840','-1','0','1920,subtitles=abc','2048']:
        assert not route([x.replace('1920',invalid) for x in hdr])
    for change in (dict(color_transfer='arib-std-b67'),dict(codec_name='h264'),dict(color_space='bt709'),dict(pix_fmt='yuv420p'),dict(field_order='tt')):
        ffprobe.return_value=pq(**change)
        assert not route(hdr)
print('HDR OK')
with patch('subprocess.run') as ffprobe:
    for name in ('vp9','vp8','mpeg4','av1','mpeg2video','vc1','wmv3'):
        ffprobe.return_value=probe(codec_name=name)
        output=route(args)[0]
        assert 'h264_mediacodec' in output
        assert (name+'_mediacodec' in output)==(name in ('vp8','vp9','av1','mpeg4'))
    ffprobe.return_value=pq(color_transfer='arib-std-b67')
    assert route([x.replace('smpte2084','arib-std-b67') for x in hdr])
    assert not route(hdr)
    fields=['bwdif=mode=send_frame:parity=auto:deint=all,'+x if x==vf else x for x in args]
    ffprobe.return_value=probe(codec_name='mpeg2video',field_order='tb')
    assert not route(args)
    out=route(fields)[0]
    assert 'h264_mediacodec' in out and 'bwdif=' in out[out.index('-vf')+1]
    assert not route([x.replace('bwdif','movie') for x in fields])
    ffprobe.return_value=probe(field_order='tt')
    assert 'hevc_mediacodec' not in route(fields)[0]
print('extra routes OK')
with patch('subprocess.run') as ffprobe:
    for height,tag in ((720,'bt709'),(480,'smpte170m'),(576,'bt470bg')):
        ffprobe.return_value=probe(codec_name='mpeg2video',height=height)
        result=route(['format=yuv420p' if x==vf else x for x in args])[0]
        assert 'colorspace='+tag in result[result.index('-vf')+1]
    result=route(args)[0]
    assert result[result.index('-vf')+1].count('setparams=')==1

android = ['-i', src.replace('19851', '19852'), '-threads', '0', '-sn', '-copyts',
           '-f', 'hls', '-hls_time', '3', '-hls_segment_type', 'mpegts',
           '-hls_base_url', 'hls/id/', '-hls_segment_filename', cache+'/a%d.ts',
           '-hls_playlist_type', 'event', cache+'/a.m3u8']
with patch('subprocess.run') as ffprobe:
    def high10(**changes):
        return probe(**dict(dict(codec_name='h264', pix_fmt='yuv420p10le',
                                 width=1920, height=1080), **changes))

    ffprobe.return_value = high10()
    prepare = w['prepare_high10']
    prepared = prepare(android)
    assert 'format=yuv420p' in prepared and 'libx264' in prepared
    assert '3' in prepared and 'expr:gte(t,n_forced*3)' in prepared
    encoded = route(prepared)[0]
    assert encoded.count('h264_mediacodec') == 1
    assert encoded.index('h264_mediacodec') > encoded.index('-i')
    assert encoded[encoded.index('-vf')+1].endswith('format=nv12')
    for extra in (['-codec:v:0','copy'], ['-vn'], ['-map','0:1'], ['-vf','scale=640:360']):
        assert prepare(extra + android) == extra + android
    for change in (dict(codec_name='hevc'), dict(pix_fmt='yuv420p'), dict(width=3840),
                   dict(color_transfer='smpte2084'), dict(field_order='tt')):
        ffprobe.return_value = high10(**change)
        assert prepare(android) == android
    assert prepare([]) == []

with patch('subprocess.run', return_value=high10()) as ffprobe, patch.dict(
        route.__globals__, run=lambda converted: 0):
    assert w['main'](android) == 0
    assert ffprobe.call_count == 1

with patch('subprocess.run', return_value=high10()), patch.dict(
        route.__globals__, run=lambda converted: 1), patch('os.execv') as fallback:
    w['main'](android)
    assert 'format=yuv420p' in fallback.call_args.args[1]
print('High 10 OK')

direct = ['-i', src, '-map', '0:0', '-map', '0:2', '-map', '-0:s',
          '-codec:v:0', 'copy', '-bsf:v', 'h264_mp4toannexb', '-start_at_zero',
          '-codec:a:0', 'libmp3lame', '-copyts', '-f', 'hls', '-hls_time', '6',
          '-hls_segment_type', 'mpegts', '-hls_segment_filename', cache+'/d%d.ts',
          '-hls_playlist_type', 'vod', cache+'/d.m3u8']
with patch('subprocess.run', return_value=high10()) as ffprobe:
    prepared = prepare(direct)
    assert 'copy' not in prepared and '-bsf:v' not in prepared
    assert '0:2' in prepared and 'libmp3lame' in prepared
    assert 'expr:gte(t,n_forced*6)' in prepared
    assert route(prepared)[0].count('h264_mediacodec') == 1
    for old,new in (('0:0','0:3'),('h264_mp4toannexb','other'),(src,'http://other/video'),
                    ('mpegts','fmp4'),(direct[-1],'/tmp/other.m3u8')):
        other = [new if arg == old else arg for arg in direct]
        assert prepare(other) == other
    ffprobe.return_value = high10(pix_fmt='yuv420p')
    assert prepare(direct) == direct
print('Direct Stream OK')

import tempfile
with tempfile.TemporaryDirectory() as tmp, patch.dict(route.__globals__, CACHE=Path(tmp)), patch('subprocess.run') as ffprobe:
    probe_wd = w['probe']
    ffprobe.return_value = high10()
    info = probe_wd(src)
    ffprobe.side_effect = subprocess.CalledProcessError(1, [])
    assert probe_wd(src) == info
    try:
        probe_wd(src+'-other')
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError('Unrelated source reused cached metadata')
print('WD retry OK')

import shlex
remux = ['-analyzeduration','200M','-probesize','1G'] + [
    {src:src+'.mkv','0:2':'0:1','libmp3lame':'copy'}.get(a,a) for a in direct]
assert w['wd_remux'](remux)[1:4] == ['3M','-probesize','5M']
assert w['wd_remux'](direct) == direct
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)/'FFmpeg.Remux-test.log'
    stream = dict(Index=0, Codec='h264', BitDepth=8, PixelFormat='yuv420p')
    def write_header():
        path.write_text(json.dumps(dict(Path=src+'.mkv',MediaStreams=[stream]))+'\n\nffmpeg '+shlex.join(remux)+'\n')
    write_header()
    assert w['known_8bit'](remux,Path(tmp))
    assert not w['known_8bit'](remux[:-1]+['other.m3u8'],Path(tmp))
    stream.update(BitDepth=10,PixelFormat='yuv420p10le')
    write_header()
    assert not w['known_8bit'](remux,Path(tmp))
    path.write_text('incomplete')
    assert not w['known_8bit'](remux,Path(tmp))
print('WD remux OK')
