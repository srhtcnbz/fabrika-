import os, math, subprocess, json, functools
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from . import kalite_kontrol as qc

W,H=720,1280
gold='#ffcf58'
ice='#72edff'
white='#fcfdff'
night='#051124'
@functools.lru_cache(None)
def font(size):
    return ImageFont.truetype('DejaVuSans-Bold.ttf',size)

def start():
    global day,sky,uv,ix,iy,light,air,glyph
    if not Path('earth.jpg').exists():
        import requests
        r=requests.get('https://threejs.org/examples/textures/planets/earth_atmos_2048.jpg',timeout=45)
        r.raise_for_status()
        Path('earth.jpg').write_bytes(r.content)
    day=np.asarray(Image.open('earth.jpg').convert('RGB').resize((2048,1024)))
    y,x=np.mgrid[:H,:W]
    rng=np.random.default_rng(24)
    k=np.exp(-((x-600)**2+(y-470)**2)/120000)
    sky=Image.fromarray(np.stack([3+6*k,7+30*k,19+50*k],2).astype('uint8'))
    d=ImageDraw.Draw(sky)
    for a,b in rng.integers([0,0],[720,1280],(1250,2)):
        v=int(rng.uniform(45,230))
        d.point((a,b),(v,v,min(255,v+40)))
    y,x=(np.mgrid[:640,:640].astype('float32')-320)/302
    rad=x*x+y*y
    iy,ix=np.where(rad<=1)
    z=np.sqrt(1-rad[iy,ix]);x=x[iy,ix];y=y[iy,ix]
    uv=((np.arcsin(y)/math.pi+.5)*1023).astype(int),((np.arctan2(x,z)/(2*math.pi)+.5)*2048).astype(int)
    light=(.11+1.34*np.maximum(0,.79*x-.35*y+.54*z)**.58)[:,None]
    air=((1-z)**4*170+7)[:,None]*np.array([.22,.65,1],dtype='float32')
    glyph=np.zeros((640,640,4),dtype='uint8')
    glyph[:,:,3]=(180*np.exp(-np.abs(rad-1)*14)).astype('uint8')
    glyph[:,:,:3]=[55,169,255]
    glyph[iy,ix,3]=255

def globe(im,cx,cy,r,offset):
    glyph[iy,ix,:3]=np.minimum(255,day[uv[0],(uv[1]-int(offset))%2048]*light+air)
    pl=Image.fromarray(glyph).resize((2*r,2*r))
    im.paste(pl,(int(cx-r),int(cy-r)),pl)

def frame(t,scenes):
    im=sky.copy();d=ImageDraw.Draw(im)
    def tx(y,s,size,c=white,x=360,limit=634):
        if not s:return
        while font(size).getlength(s)>limit:size-=1
        if i in (0,1,2,3,5) and (130<y<315 or y>=720 and y<1000 or y==646 or y==565 or y==490 or y==555 or y==1030 or y==1086 or y==1096):
            w=font(size).getlength(s)/2+14
            d.rounded_rectangle((x-w,y-size*.63,x+w,y+size*.63),16,night)
        d.text((x,y),s,font=font(size),anchor='mm',fill=c,stroke_width=2,stroke_fill=night)
    def dot(x,y,r,c):d.ellipse((x-r,y-r,x+r,y+r),c)
    def arrow(x,y,end,color):
        d.line((x,y,end,y),color,8)
        d.polygon([(end+18,y),(end-8,y-14),(end-8,y+14)],color)
    local=t
    for i,sc in enumerate(scenes):
        if local<sc['dur'] or i==len(scenes)-1:break
        local-=sc['dur']
    u=min(1,local/sc['dur']);e=u*u*(3-2*u)
    def person(x,y,s,lean):
        def pt(a,b):return (int(x+s*(a-lean*b)),int(y+s*b))
        def line(path,w,col):
            d.line([pt(*p) for p in path],col,int(w*s),joint='curve')
            for p in path:dot(*pt(*p),w*s/2,col)
        shade='#c07826'
        line([(0,-111),(-35,-60),(-60,-20)],24,shade)
        line([(-60,-20),(-46,-18)],19,shade)
        line([(0,-171),(-43,-142),(-67,-165)],17,shade)
        line([(0,-111),(0,-173)],43,gold)
        line([(0,-111),(29,-64),(22,-11)],25,gold)
        line([(22,-11),(45,-11)],19,gold)
        line([(0,-172),(30,-140),(59,-160)],18,gold)
        dot(*pt(0,-221),27*s,gold)
    if i==0:
        p=min(1,u*2.5)
        globe(im,360+int(19*math.cos(70*local)*max(0,1-abs(u-.4)*13)),1450,770,int(-880+1050*(1-(1-p)**2)))
        if p<1:
            tx(165,'Dünya beş saniye',60)
            tx(253,'dursa…',78,gold)
            tx(946,'Sen durur musun?',69,gold)
        else:
            tx(164,'Zemin',61)
            tx(253,'',79,ice)
            tx(946,'Sen durur musun?',69,gold)
        x=140+380*max(0,(u-.4)/.6)
        for k in range(12):
            xx=(k*67+510*p)%800-40
            d.line((xx,731,xx-29,777),ice if p<1 else '#ff573d',8)
        d.line((35,728,685,728),white if p<1 else '#ff573d',10)
        for k in range(8):
            xx=x-95-(615*t+k*99)%470
            d.line((xx-114,440+k*29,xx,440+k*29),ice if k%2 else white,4)
        person(x,728-74*max(0,u-.4),1.23,.06+.23*e)
        arrow(x-70,337,x+102,gold)
        if p<1:tx(1086,'DOĞU →',45,ice)
        
    if i==1:
        globe(im,360,660,int(269+240*e),170+590*u)
        tx(167,'Ekvator',58)
        tx(254,'Dünya’yla dönüyorsun.',52,ice)
        xx=144+402*u
        d.line((70,630,650,630),night,20)
        d.line((70,630,650,630),ice,8)
        d.line((70,630,xx,630),gold,10)
        ring=28+int(28*((t*2)%1))
        d.ellipse((xx-ring,630-ring,xx+ring,630+ring),outline=gold,width=4)
        dot(xx,630,25,night);dot(xx,630,16,gold)
        tx(490,'SEN',48,gold,xx)
        arrow(xx-46,570,xx+65,gold)
        tx(972,'DOĞU  →',56,gold)
    if i==2:
        globe(im,360,int(660+770*min(1,2*u)),int(509+303*min(1,2*u)),760+578*u)
        tx(162,'Doğuya doğru',55)
        tx(266,'≈ 464 m/s',86,gold)
        for k in range(25):
            xx=(k*273-970*t)%1100-210
            cy=492+k*15
            d.line((xx-147,cy,xx,cy),ice if k%2 else white,3)
        person(230+201*u,790,1.5,.18)
        arrow(150,374,258+314*u,gold)
        if local>.55:
            progress=min(1,local-.55)
            d.rounded_rectangle((49,882,671,1140),25,night)
            d.line((95,943,625,943),ice,4)
            for k in range(11):
                xp=95+53*k
                d.line((xp,923,xp,963),white,4)
            dot(95+530*progress,943,19,gold)
            tx(1051,'1 saniyede 464 m',57,white)
    if i==3:
        stop=min(1,local/.48)
        tx(165,'Yer duruyor!' if u<.34 else 'EYLEMSİZLİK',70)
        tx(287,'Sen   464 m/s  →',52,gold)
        xx=130+389*max(0,(local-.48)/(sc['dur']-.48))
        for k in range(18):
            x1=(92*k+310*stop)%828-55
            d.polygon([(x1,751),(x1+43,751),(x1+13,795),(x1-30,795)],ice if stop<1 else '#ff604a')
        d.line((24,745,696,745),white if stop<1 else '#ff604a',12)
        person(xx,740-38*e,1.23,.19)
        arrow(60,361,xx+100,gold)
        tx(898,'Zemin   0 m/s' if stop==1 else 'Zemin   464 m/s',56,ice)
    if i==4:
        tm=round(min(5,max(0,local-.2)),1)
        tx(158,'5 saniyede' if tm<5 else '5 saniye doldu',58)
        tx(253,'kaç metre?' if tm<5 else '464 × 5',64,gold)
        dot(360+237*math.sin(tm*math.pi*.4),579-237*math.cos(tm*math.pi*.4),21,white)
        d.arc((118,337,602,821),0,360,'#213753',14)
        d.arc((118,337,602,821),-90,-90+72*tm,gold,14)
        for k in range(50):
            angle=k*math.pi/25
            d.line([(360+l*math.sin(angle),579-l*math.cos(angle)) for l in (207 if k%10==0 else 217,226)],ice,4 if k%10==0 else 2)
        tx(555,('%0.1f'%tm).replace('.',','),116)
        tx(660,'SANİYE',37,ice)
        tx(908,('{:,} m'.format(round(tm*464))).replace(',','.'),68,gold)
        for k in range(5):
            x1=68+k*119
            d.rounded_rectangle((x1,978,x1+103,998),9,'#233550')
            if tm>k:d.rounded_rectangle((x1,978,x1+max(2,int(103*min(1,tm-k))),998),9,gold)
    if i==5:
        tx(173,'≈ 2,32 km',98,gold)
        tx(297,'Sahayı ölçelim.' if u<.61 else 'Bir sahanın boyu',55)
        w=int(575-100*e)
        x=360-w//2
        h=int(w*68/105)
        y=640-h//2
        for n in range(10):
            d.rectangle((x+w*n//10,y,x+w*(n+1)//10,y+h),'#087057' if n%2 else '#0d8564')
        d.rectangle((x,y,x+w,y+h),outline=white,width=6)
        d.line((360,y,360,y+h),white,5)
        rr=int(w*9.15/105)
        d.ellipse((360-rr,640-rr,360+rr,640+rr),outline=white,width=4)
        dot(360,640,5,white)
        for direction in [-1,1]:
            end=360+direction*(w//2)
            for l,r in [(0.157,0.29),(0.052,0.13)]:
                near=end-direction*w*l
                d.rectangle((min(near,end),640-r*h,max(near,end),640+r*h),outline=white,width=4)
        progress=min(1,u*1.65)
        d.line((x,906,x+w,906),white,3)
        d.line((x,906,x+w*progress,906),gold,9)
        d.line((x+w*progress,y-20,x+w*progress,906),gold,6)
        dot(x+w*progress,906,13,gold)
        for p in [x,x+w]:d.line((p,884,p,928),gold,6)
        tx(1016,'105 metre',75,gold)
    if i==6:
        count=min(22,1+int(45*u))
        tx(163,'Uç uca dizelim.' if count<22 else '22 saha + 10 m',62)
        tx(281,f'{count} saha' if count<22 else '≈ 2.320 m',80,gold)
        for k in range(22):
            left=52+k*27
            d.rectangle((left,420,left+23,486),gold if k<count else '#233a55')
        if count==22:
            d.rectangle((646,420,649,486),ice)
            d.line((648,489,648,554,568,554),ice,4)
            tx(556,'+10 m',72,ice,483)
            tx(556,'2.310 m',68,gold,176)
        else:
            tx(556,f'{count*105:,} m'.replace(',','.'),60,ice)
        for k in range(23):
            x=45+(k-min(19.25,max(0,45*u-2)))*204
            if x<-205 or x>730:continue
            if k==22:
                d.rectangle((x,698,x+19,826),ice)
                continue
            d.rectangle((x,698,x+201,826),'#088157' if k<count else '#203749')
            d.rectangle((x+4,702,x+197,822),outline=white,width=3)
            d.line((x+100,702,x+100,822),white,3)
            d.ellipse((x+84,746,x+116,778),outline=white,width=3)
            for z in [4,166]:d.rectangle((x+z,730,x+z+31,794),outline=white,width=3)
            if 0<=x+100<=685:tx(881,str(k+1),67,ice,int(x+100))
        if count==22:
            tx(1003,'Dünya durdu.',55)
            tx(1097,'Sen durmadın.',68,gold)
        else:tx(1048,'Her saha 105 metre',50)
    tx(75,'P R O M P T L A B',22,ice)
    if i in (0,1,2,5,6):return im
    if i in (3,4):
        d.rounded_rectangle((36,1017,684,1195),26,night,outline='#416384',width=2)
        tx(1065,'Net kuvvet sıfır,' if i==3 else 'Direnç yok.',70,white,limit=610)
        tx(1140,'hızın sabit.' if i==3 else 'Hız sabit.',68,ice,limit=610)
        return im
    sub=sc['sub']
    if len(sub)==2:sub=sub[0] if u<.51 else sub[1]
    else:sub=sub[0]
    d.rounded_rectangle((35,1044,685,1149),25,night,outline='#385577',width=2)
    tx(1094,sub,47,white,limit=612)


    return im

def render(ss,audio,path):
    start()
    count=round(30*sum(s["dur"] for s in ss))
    proc=subprocess.Popen([qc._ffmpeg_exe(),"-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","720x1280","-r","30","-i","-","-i",audio,"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","17","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart",path],stdin=subprocess.PIPE)
    try:
        for k in range(count):
            proc.stdin.write(frame(k/30,ss).tobytes())
    finally:
        proc.stdin.close()
    if proc.wait():raise RuntimeError("MP4 üretilemedi")


def preview():
    from . import tts,music,son_kurgu,notify,main
    idea=json.loads(Path(__file__).with_name("yonetmen.json").read_text())
    ss=idea["scenes"]
    spec=dict(brand_id="tema_belgesel",scenes=ss,voice_style="belgesel",lang="tr",ritim="sinema",seed=idea["title"])
    idea["spec"]=spec
    audio=tts.synth(spec,main.load_channels()[0]["video"]["voice_name"])
    if not audio:raise RuntimeError("TTS başarısız")
    audio=music.mix(music.make(spec,idea["title"]),audio,music.make_sfx(spec))
    clip="dunya.mp4"
    render(ss,audio,clip)
    rap=qc.olc(clip,spec)
    qc.yazdir(rap)
    idea["kalite"]=rap
    score,ok,data=son_kurgu.evaluate(clip,idea)
    print("Öneri:",str(data["duzelt"])[:450])
    if not ok:raise RuntimeError("Hedefe ulaşılmadı")
    idea.update(id="test",channel="demiryolu_tr",score=score)
    notify.send_for_review(idea,clip,auto=True,label="🌍 Dünya • TTS’li animasyon • yalnız Telegram • otomatik kare puanı")