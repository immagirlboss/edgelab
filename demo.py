"""Render the first paired CPU trace as a 30-second comparison."""
import json, subprocess, imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
from pathlib import Path

records = [json.loads(line) for line in open('isolated.ndjson')]
@lru_cache(None)
def font(size,bold):
    path = Path('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if bold else '')+'.ttf')
    return ImageFont.truetype(str(path) if path.exists() else ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'),size)

def frame(t):
    img=Image.new('RGB',(1280,720),'#0b1628')
    d=ImageDraw.Draw(img)
    white='#f1f6ff'
    muted='#afc2d7'
    green='#58e4b0'
    def label(x,y,s,size=22,col=white,b=True):
        d.text((x,y),s,font=font(size,b),fill=col,anchor='lt')
    label(52,38,'EDGELAB     /     CPU INFERENCE',19,green)
    label(960,38,'APPLE M2    •    PAIR 01 / 04',18,muted)
    label(50,88,'Three models share one worker',48)
    label(52,154,'Front   /   MobileNetV2               Inspection   /   ResNet-18               Archive   /   SqueezeNet 1.1',23,muted,False)
    time=max(0,min(10,(t-4)/1.8))
    for x,mode,color in [(50,'FIFO','#ffb477'),(656,'Governor',green)]:
        d.rounded_rectangle((x,211,x+574,519),20,fill='#172841')
        label(x+28,239,mode,28,color)
        trace=[r for r in records if r['pair']==1 and r['mode']==mode and r['elapsed']<=time]
        rows=trace[-1]['rows'] if trace else None
        val=sum(r['missed'] for r in rows[:2]) if rows else 0
        label(x+28,296,str(val),64)
        label(x+137,316,'critical deadlines missed',24,muted,False)
        for i,name in enumerate(['Front p95','Inspection p95']):
            y=395+i*43
            n=rows[i]['p95_ms'] if rows else 0
            label(x+28,y,name,19)
            d.rounded_rectangle((x+190,y+3,x+431,y+15),5,fill='#2b415c')
            if n:
                d.rounded_rectangle((x+190,y+3,x+190+min(241,n*1.6),y+15),5,fill=color)
            label(x+445,y,f'{n:.1f} ms' if n else '—',19,color)
    d.rectangle((54,552,1226,558),fill='#324863')
    d.rectangle((445,552,835,558),fill='#b9794b')
    d.ellipse((45+1172*time/10,546,63+1172*time/10,564),fill=white)
    label(52,577,'0 s',17,muted)
    label(551,577,'4× archive arrivals',18,'#ffb477')
    label(1185,577,'10 s',17,muted)
    caption=('The same arrival schedule runs twice. Both panels replay recorded results.' if t<5 else
             'FIFO starts jobs in arrival order. The governor prioritizes front and inspection.' if t<10 else
             'Archive traffic quadruples. The governor checks time until the next front frame.' if t<16 else
             'If an archive job is unlikely to fit, the governor skips it before inference.' if t<22 else
             'Pair 1 had 52 skips. The governor finished 158 archive frames on time vs. 162 for FIFO.' if t<26 else
             'Across four pairs, critical misses fell from 90 to 5. The governor skipped 164 jobs.')
    label(52,639,caption,24,white)
    d.rectangle((0,713,int(1280*t/30),720),fill=green)
    return img

with subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','15','-i','-','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart','demo.mp4'],stdin=subprocess.PIPE) as p:
    for n in range(450):
        im=frame(n/15)
        if n==340: im.save('preview.png')
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError('FFmpeg failed')
