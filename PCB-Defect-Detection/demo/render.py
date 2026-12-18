"""Render the 60 second demo from captured PCB Vision screens and motion samples."""
import argparse
import json
import subprocess
import sys
import time
from functools import lru_cache

import cv2
import numpy as np

from graphics import (W,H,WORK,annotate,confirmation,cursor,ramp,clamp,titles)
from timeline import CAMERA, POINTER, NOTES, tween

sys.path.insert(0,str(WORK / 'deps'))
import imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = WORK.parent
SHOTS = WORK / 'shots'
CUES = json.loads((ROOT/'cues.json').read_text(encoding='utf-8-sig'))
DATA = json.loads((WORK/'scene.json').read_text(encoding='utf8'))
cv2.setNumThreads(5)

@lru_cache(8)
def shot(name):
    im=cv2.imread(str(SHOTS / f'{name}.png'))
    if im is None:
        raise FileNotFoundError(name)
    return im

@lru_cache(4)
def strip(name,i):
    im=cv2.imread(str(SHOTS / f'{name}{i:02}.png'))
    if im is None:
        raise FileNotFoundError((name,i))
    return im

def dissolve(a,b,k):
    if k <= .001: return a
    if k >= .999: return b
    return cv2.addWeighted(a,1-k,b,k,0)

def scan(light,s):
    f=clamp(s)*60
    i=min(int(f),59)
    name='light_scan_' if light else 'dark_scan_'
    return dissolve(strip(name,i),strip(name,i+1),f-i)

def frame_at(src,camera):
    cx,cy,w=camera
    h=w*H/W
    k=W/w
    cx=np.clip(cx,w/2,src.shape[1]/2-w/2)
    cy=np.clip(cy,h/2,src.shape[0]/2-h/2)
    tx,ty = W/2-cx*k,H/2-cy*k
    matrix=np.array(((k/2,0,tx),(0,k/2,ty)))
    f=cv2.warpAffine(src,matrix,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    return f, lambda x,y: (x*k+tx,y*k+ty)

@lru_cache(None)
def vignette():
    def smooth(x):
        v=np.clip(x,0.,1.)
        return v*v*(3-2*v)
    y,x = np.ogrid[:H,:W]
    a = smooth((x-770)/406.) * smooth((y-109)/195.) * smooth((959-y)/190.)
    base=np.empty((H,W,3),np.uint8)
    glow=6*np.exp(-(((x-951)/589)**2+((y-522)/435)**2))
    for channel,c in enumerate([16,14,13]):
        base[:,:,channel]=(c+glow).astype('uint8')
    return base,a.astype(np.float32),(1-a).astype(np.float32)

def branded(t,end):
    s=clamp((t-54.73)/4.8) if end else clamp(t/3.96)
    img=scan(False,s)
    z=1.54+.135*(s if end else 1-s)
    x=1416-22*s
    y=529+12*s
    md=np.array(((z,0,x-480*z),(0,z,y-282*z)))
    f=cv2.warpAffine(img,md,(W,H),flags=cv2.INTER_CUBIC)
    base,a,b=vignette()
    cv2.blendLinear(f,base,a,b,dst=f)
    titles(f,t,end)
    opacity=ramp(t,0,.42)*(1-ramp(t,59.26,60))
    if opacity<.999:
        f=cv2.convertScaleAbs(f,alpha=opacity)
    return f

def homepage(t,light,camera):
    name='home' if not light else ('light' if t<9.56 else 'hover')
    src=shot(name)
    src[150:734,1766:2726] = scan(light,(t-6.25)/3.75 if light else (t-3.37)/3.11)
    return frame_at(src,camera)

def portal(t,camera):
    if t<6.25 or t>=6.96:
        return homepage(t,t>=6.25,camera)
    f,screen=homepage(t,False,camera)
    new,_=homepage(t,True,camera)
    x,y=screen(1285,37)
    radius=int(np.hypot(x,H-y)*ramp(t,6.25,6.96))
    if radius>0:
        mask=np.zeros((H,W),np.uint8)
        center=round(x),round(y)
        cv2.circle(mask,center,radius,255,-1)
        cv2.copyTo(new,mask,f)
        cv2.circle(f,center,radius,(85,156,253),3,cv2.LINE_AA)
    return f,screen

@lru_cache(1)
def comparison():
    dst=shot('compare').copy()
    org=shot('original')
    # Remove only the stationary divider. Retain both labels and the toolbar.
    dst[886:2029,1113:1127]=org[886:2029,1113:1127]
    mask=np.zeros((82,82),np.uint8)
    cv2.circle(mask,(41,41),39,255,-1,cv2.LINE_AA)
    handle=shot('compare')[1416:1498,1079:1161].copy()
    return dst,mask,handle

def slide(t):
    x=round(2*tween(POINTER,min(34.12,max(31.25,t)),True)[0])
    src,mask,handle=comparison()
    # The two canvas layers share one native board transform at 228% zoom.
    src[896:2000,541:x]=shot('original')[896:2000,541:x]
    src[896:2000,x:1668]=shot('result')[896:2000,x:1668]
    src[886:896,541:1668]=shot('original')[886:896,541:1668]
    src[2000:2029,541:1668]=shot('original')[2000:2029,541:1668]
    src[886:2029,x-2:x+2]=(0,79,238)
    cv2.copyTo(handle,mask,src[1416:1498,x-41:x+41])
    return src

def inspector(t):
    if 30<=t<35:
        return slide(t)
    if 36.25<=t<41.85:
        focus=t<41.25
        age=t-(36.25 if focus else 41.25)
        base=shot('selected' if focus else 'fit')
        if age>=.6:
            return base
        src=base.copy()
        x,y,w,h=DATA['crop']
        src[y*2:(y+h)*2,x*2:(x+w)*2]=strip('focus' if focus else 'unfocus',min(36,int(age*60)+1))
        return src
    if t<46.25: return shot('result')
    if t<47.05: return shot('without_sh')
    return shot('only_cs' if t<52.02 or t>52.62 else 'png')

def app(t):
    cam=tween(CAMERA,t)
    if t<10.07:
        return portal(t,cam)
    if t<21.53:
        name = ('preview' if t<12.5 else 'tile' if t<16.25 else
                'preview' if t<17.5 else 'adjusted' if t<20.81 else 'run')
        f,screen=frame_at(shot(name),cam)
        if t<10.41:
            f=dissolve(portal(t,cam)[0],f,ramp(t,10.07,10.41))
        if t<21.29:
            return f,screen
    if t<22.69:
        busy,bpos=frame_at(shot('busy'),(720,490,981-118*ramp(t,21.29,22.64)))
        if t<21.53:
            return dissolve(f,busy,ramp(t,21.29,21.53)),screen
        if t<22.37:
            return busy,bpos
        f,screen=frame_at(shot('result'),cam)
        return dissolve(busy,f,ramp(t,22.37,22.69)),screen
    return frame_at(inspector(t),cam)

def frame(t):
    if t<3.29: return branded(t,False)
    if t>=55.5: return branded(t,True)
    f,screen=app(t)
    for n in NOTES:
        annotate(f,t,screen,*n)
    opacity=ramp(t,4.07,4.41)*(1-ramp(t,52.6,52.88))
    opacity*=1-ramp(t,21.29,21.5)+ramp(t,22.54,22.87)
    opacity*=1-ramp(t,10.09,10.29)+ramp(t,10.4,10.62)
    x,y=screen(*tween(POINTER,t,True))
    cursor(f,x,y,t,CUES['clicks'],opacity)
    confirmation(f,t)
    if t<4.08:
        return dissolve(branded(t,False),f,ramp(t,3.29,4.08))
    if t>54.72:
        return dissolve(f,branded(t,True),ramp(t,54.72,55.5))
    return f

def preview():
    times=[1.8,4.5,6.25,6.65,7.62,9.7,10.67,12.6,14.4,16.28,18,21.25,
           21.94,24,26.4,29.97,31.29,32.55,34.03,36.25,36.55,38.9,41.25,43.7,
           46.3,48.4,50.92,52.51,53.65,57.31]
    for n in range(0,len(times),9):
        board=np.full((3*308,3*540,3),35,dtype=np.uint8)
        for i,t in enumerate(times[n:n+9]):
            f=frame(t)
            p=cv2.resize(f,(536,302),interpolation=cv2.INTER_AREA)
            x,y=i%3*540,i//3*308
            board[y+2:y+304,x+2:x+538]=p
            cv2.imwrite(str(WORK/f'f{t}.jpg'),f,[cv2.IMWRITE_JPEG_QUALITY,94])
        cv2.imwrite(str(WORK/f'preview{n//9}.png'),board)
    print('Storyboard generated.',flush=True)

def optional_captions(path):
    # FFmpeg marks a sole MP4 caption track as enabled even when its default
    # disposition was cleared. Leave it available from the player's CC menu.
    with path.open('r+b') as stream:
        header=stream.read(1024*1024)
        marker=header.find(b'tx3g')
        if marker<0:
            return
        track=header.rfind(b'trak',0,marker)
        tkhd=header.find(b'tkhd',track,marker)
        handler=header.find(b'hdlr',track,marker)
        if 0<track<tkhd<handler and header[handler+12:handler+16]==b'sbtl':
            flags=tkhd+7
            stream.seek(flags)
            stream.write(bytes([header[flags] & 0xfe]))

def render(fps):
    start=time.monotonic()
    dest=ROOT/'PCB-Vision-Demo.mp4'
    tmp=WORK/'encoded.mp4'
    args=[FF,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s:v',f'{W}x{H}',
          '-r',str(fps),'-i','pipe:0','-i',str(WORK/'mix.wav'),'-i',str(ROOT/'PCB-Vision-Demo.vi.srt'),
          '-map','0:v:0','-map','1:a:0','-map','2:s:0','-c:s','mov_text','-disposition:s:0','0',
          '-metadata:s:s:0','language=vie','-metadata:s:s:0','handler_name=Tiếng Việt',
          '-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-crf','16','-preset','veryfast',
          '-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
          '-threads','8','-g',str(2*fps),'-c:a','aac','-b:a','192k','-ar','48000',
          '-metadata','title=PCB Vision | Phát hiện lỗi bảng mạch bằng AI',
          '-movflags','+faststart','-t','60',str(tmp)]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        for index in range(fps*60):
            f=frame(index/fps)
            proc.stdin.write(memoryview(f))
            if index%(fps*5)==fps*5-1:
                print(f'{(index+1)/fps:2.0f} s   {time.monotonic()-start:.1f} s elapsed',flush=True)
        proc.stdin.close()
        if proc.wait(): raise RuntimeError('Encoding failed')
    optional_captions(tmp)
    tmp.replace(dest)
    print(dest, dest.stat().st_size,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--preview',action='store_true')
    p.add_argument('--fps',type=int,default=60)
    cfg=p.parse_args()
    if cfg.preview:
        preview()
    else:
        render(cfg.fps)
