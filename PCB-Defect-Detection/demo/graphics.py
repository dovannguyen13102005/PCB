"""Screen-space motion graphics used by the PCB Vision demo."""
import math
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

WORK = Path(__file__).resolve().parent / 'work'
W,H = 1920,1080
ORANGE = '#ff853f'
INK = (18,21,27,252)
AMBER_BGR = (34,104,250)
WHITE = '#fafbfc'
MUTED = '#d3d9e1'

def clamp(x):
    return min(1.,max(0.,x))

def ease(x):
    x = clamp(x)
    return x*x*x*(x*(6*x-15)+10)

def ramp(t,a,b):
    return ease((t-a)/(b-a))

@lru_cache(None)
def font(px, weight=550):
    return ImageFont.truetype(str(WORK / f'inter{weight}.ttf'),px)

def label(draw,x,y,text,px,weight=550,color=WHITE,track=0):
    face = font(px,weight)
    if not track:
        draw.text((x,y),text,font=face,fill=color,anchor='ls')
        return
    for char in text:
        draw.text((round(x),y),char,font=face,fill=color,anchor='ls')
        x+=face.getlength(char)+track

def sprite(layer):
    a = np.asarray(layer)
    return np.ascontiguousarray(a[:,:,2::-1]), np.ascontiguousarray(a[:,:,3],dtype=np.float32)/255

def over(frame,layer,x,y,opacity=1.0):
    if opacity <= .002:
        return
    src,mask = layer
    x,y = round(x),round(y)
    h,w = mask.shape
    u,v = max(0,-x),max(0,-y)
    r,b = min(w,W-x),min(h,H-y)
    if r <= u or b <= v:
        return
    part = frame[y+v:y+b,x+u:x+r]
    alpha = mask[v:b,u:r]
    if opacity<.999:
        alpha = alpha*opacity
    cv2.blendLinear(src[v:b,u:r],part,alpha,1-alpha,dst=part)

@lru_cache(None)
def title(end,stage):
    sheet = Image.new('RGBA',(1040,210))
    d = ImageDraw.Draw(sheet)
    if stage==0:
        d.rounded_rectangle((2,45,74,49),radius=2,fill=ORANGE)
        label(d,100,55,('ẢNH MẪU   /   E_005906.jpg' if end else 'KIỂM TRA QUANG HỌC TỰ ĐỘNG'),23,650,ORANGE,3.2)
    elif stage==1:
        label(d,0,151,'PCB',138,720,WHITE,-6)
        label(d,294,151,'Vision',138,450,WHITE,-6)
    elif stage==2:
        label(d,4,62,('4 vùng nghi lỗi thuộc 3 loại' if end else 'Phát hiện lỗi bảng mạch bằng AI'),43,550,MUTED,-1.15)
    else:
        fields = (['YOLO11s','Ngưỡng 0,30','Xử lý 0,09 giây'] if end else ['YOLO11s','9 loại lỗi','Định vị trên ảnh'])
        x = 6
        for n,s in enumerate(fields):
            if n:
                d.ellipse((x+22,35,x+29,42),fill=ORANGE)
                x+=56
            label(d,x,48,s,29,550,'#c5cbd3')
            x+=round(font(29).getlength(s))
    return sprite(sheet.crop((0,0,880,[78,190,90,75][stage])))

def titles(frame,t,end=False):
    start = 55.08 if end else .05
    leave = 60.1 if end else 3.82
    for i,(y,delay) in enumerate([(294,.04),(389,.13),(584,.32),(699,.5)]):
        p = ramp(t,start+delay,start+delay+.62)
        q = ramp(t,leave-.58+i*.04,leave+i*.04)
        over(frame,title(end,i),135-33*(1-p)-50*q,y+18*(1-p),p*(1-q))

@lru_cache(None)
def note(eyebrow,heading,detail):
    width = int(max(font(40,650).getlength(heading),font(28,450).getlength(detail),
                    font(21,650).getlength(eyebrow)+len(eyebrow)*1.8+56))+80
    height = 194
    outer = (width+104,height+104)
    shadow = Image.new('RGBA',outer)
    d = ImageDraw.Draw(shadow)
    d.rounded_rectangle((51,65,width+53,height+67),radius=30,fill=(4,10,22,77))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    bg = Image.new('RGBA',outer)
    d=ImageDraw.Draw(bg)
    d.rounded_rectangle((52,52,width+52,height+52),radius=26,fill=INK,outline='#40434b',width=2)
    d.rounded_rectangle((90,94,127,97),radius=2,fill=ORANGE)
    label(d,142,104,eyebrow,21,650,ORANGE,1.8)
    label(d,89,165,heading,40,650,WHITE,-.7)
    label(d,90,212,detail,28,450,MUTED,-.25)
    return sprite(Image.alpha_composite(shadow,bg)),width,height

def line(frame,pt1,pt2):
    a,b = [tuple(round(x*16) for x in p) for p in [pt1,pt2]]
    cv2.line(frame,a,b,(255,245,233),5,cv2.LINE_AA,4)
    cv2.line(frame,a,b,AMBER_BGR,3,cv2.LINE_AA,4)

@lru_cache(None)
def pin():
    im=Image.new('RGBA',(168,168))
    d=ImageDraw.Draw(im)
    d.ellipse((4,4,164,164),fill=(255,109,31,55))
    d.ellipse((37,37,131,131),fill='#ff6a1c',outline='white',width=10)
    return sprite(im.resize((42,42),Image.Resampling.LANCZOS))

def annotate(frame,t,screen,a,b,x,y,anchor,eyebrow,heading,detail):
    if t<a or t>b:
        return
    layer,w,h=note(eyebrow,heading,detail)
    p=ramp(t,a,a+.37)
    q=ramp(t,b-.26,b)
    opacity=p*(1-q)
    # Negative x aligns a callout with the right safe margin.
    if x<0: x=W+x-w
    y+=28*(1-p)+14*q
    if anchor:
        ax,ay=screen(*anchor)
        if ax<x:
            tx,ty=x+5,y+h*.48
        elif ax>x+w:
            tx,ty=x+w-5,y+h*.48
        else:
            tx,ty=min(max(ax,x+38),x+w-38),y+5 if ay<y else y+h-5
        k=ramp(t,a+.06,a+.44)*(1-ramp(t,b-.33,b-.01))
        if k>.01:
            line(frame,(tx,ty),(tx+(ax-tx)*k,ty+(ay-ty)*k))
        over(frame,pin(),ax-21,ay-21,ramp(t,a+.21,a+.42)*(1-q))
    over(frame,layer,x-52,y-52,opacity)

@lru_cache(None)
def downloaded():
    im = Image.new('RGBA',(964,448))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((50,46,914,400),radius=38,fill=(16,19,25,255),outline='#41444a',width=2)
    tile=Image.open(WORK/'E_005906_detected.png').convert('RGB')
    mask=Image.new('L',tile.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,225,225),radius=12,fill=255)
    im.paste(tile,(116,110),mask)
    d.ellipse((397,133,435,171),fill='#46d9a1')
    d.line([(407,152),(413,158),(425,144)],fill='#0f2223',width=4,joint='curve')
    label(d,453,161,'ĐÃ TẢI ẢNH ĐÁNH DẤU',22,650,'#63e6b0',1.6)
    label(d,395,237,'E_005906_detected.png',36,650)
    label(d,396,293,'226 × 226 px   ·   58,1 KiB',28,450,MUTED)
    return sprite(im)

def confirmation(frame,t):
    p=ramp(t,52.61,53.06)
    q=ramp(t,54.74,55.25)
    k=p*(1-q)
    if k<=0: return
    # Dim and gently defocus the application under the export receipt.
    soft=cv2.resize(frame,(320,180),interpolation=cv2.INTER_LINEAR)
    soft=cv2.GaussianBlur(soft,(7,7),1.7)
    soft=cv2.resize(soft,(W,H))
    cv2.addWeighted(frame,1-p,soft,p*.4,2*p,dst=frame)
    over(frame,downloaded(),478,316+44*(1-p)-25*q,k)

@lru_cache(18)
def arrow(step=10):
    # Render at 4x to keep the outline clean on light and dark canvases.
    im=Image.new('RGBA',(384,384))
    pts=[(0,0),(1,39),(11,30),(19,47),(27,43),(19,27),(33,26)]
    s=(.81+.019*step)*4
    pts=[(round(144+x*s),round(112+y*s)) for x,y in pts]
    d=ImageDraw.Draw(im)
    d.polygon([(x+4,y+12) for x,y in pts],fill=(9,12,15,162))
    im=im.filter(ImageFilter.GaussianBlur(10))
    d=ImageDraw.Draw(im)
    d.polygon(pts,fill='white')
    d.line(pts+pts[:1],fill='#17191f',width=10,joint='curve')
    return sprite(im.resize((96,96),Image.Resampling.LANCZOS))

@lru_cache(None)
def halo():
    im=Image.new('RGBA',(336,336))
    d=ImageDraw.Draw(im)
    d.ellipse((24,24,312,312),fill=(255,120,37,46),outline=(251,106,23,147),width=5)
    return sprite(im.resize((84,84),Image.Resampling.LANCZOS))

@lru_cache(50)
def ripple(i):
    im=Image.new('RGBA',(600,600))
    r=42+round(222*(1-(1-i/40)**2))
    d=ImageDraw.Draw(im)
    d.ellipse((300-r,300-r,300+r,300+r),outline='#ff651d',width=13)
    return sprite(im.resize((150,150),Image.Resampling.LANCZOS))

def cursor(frame,x,y,t,clicks,opacity):
    if opacity<.003: return
    last=max((a for a in clicks if a<=t),default=-1)
    age=t-last
    s = 10
    if 0<=age<.55:
        p=age/.55
        over(frame,ripple(round(40*p)),x-75,y-75,opacity*(1-p*p))
        s=round(10*(1-math.sin(math.pi*clamp(age/.24))))
    if 31.32<t<34.13: s=4
    over(frame,halo(),x-42,y-42,opacity)
    over(frame,arrow(s),x-36,y-28,opacity)
