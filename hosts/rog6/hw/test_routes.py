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
