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
    k=np.exp(-((x-490)**2+(y-530)**2)/165000)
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
        while font(size).getlength(s)>limit:size-=1
        if i in (0,1,2,3,5) and (130<y<315 or y>=720 and y<1000 or y==526):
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
    if i<3:
        radius=int([int(602-289*min(1,local/.98)) if local<1.04 else 316+int(32*u),315+72*e,358-55*e][i])
        globe(im,360,655,radius,[-680+990*min(1,local/1.04),310+190*e,500+200*e][i])
        if i==0:
            if local<1.04:
                tx(196,'DÜNYA DURSA...',69)
                tx(987,'1.670 km/sa',69,gold)
            else:
                tx(186,'DÜNYA DURDU.',66)
                tx(280,'Ya sen?',66,gold)
                d.line((65,655,655,655),ice,5)
                x=102+448*min(1,(local-1.04)/(sc['dur']-1.04))
                arrow(x-84,626,x+17,gold)
                dot(x,655,19,gold)
                tx(976,'ZEMİN   0 km/sa',44,ice)
            tx(1110,'5 SANİYELİK DENEY',32)
        else:
            r=radius*302/320
            d.line((360-r,655,360+r,655),gold,4)
            xx=360+min(300,r)*math.sin(-.97+1.94*u)
            dot(xx,655,17,night);dot(xx,655,11,gold)
            arrow(xx-68,613,xx+35,gold)
            tx(731,'SEN' if i==1 else 'EKVATOR',31,gold)
            if i==1:
                tx(167,'Durmadan önce',55);tx(245,'Ekvator’dasın.',61,ice)
                tx(968,'Batıdan doğuya  →',37)
            else:
                tx(165,'1.670 km/sa',82,gold);tx(258,'≈ 464 metre / saniye',40)
                tx(978,'Ekvator’daki yaklaşık hız',32,ice)
    if i==3:
        tx(155,'Zemin duruyor.',60)
        tx(242,'Sen devam ediyorsun.',48,gold)
        globe(im,360,1440,812,700)
        d.line((25,654,694,654),ice,4)
        x=110+464*max(0,u-.22)/.78
        for k in range(1,6):d.line((x-13-k*18,591+k*8,x-20,591+k*8),gold,3)
        dot(x,610,23,gold);arrow(x+34,610,x+84,gold)
        tx(526,'SEN',34,gold,x)
        tx(757,'ZEMİN  •  0 km/sa',36)
        tx(966,'EYLEMSİZLİK',45,ice)
    if i==4:
        tm=min(5,local if i==4 else scenes[4]['dur']+local)
        tx(156,'Direnç yoksa',47)
        tx(255,('%0.1f saniye'%tm).replace('.',','),73,ice)
        d.arc((116,355,604,843),0,360,'#213753',14)
        d.arc((116,355,604,843),-90,-90+72*tm,gold,14)
        for k in range(50):
            a=k*math.pi/25
            d.line([(360+l*math.sin(a),599-l*math.cos(a)) for l in (207 if k%10==0 else 217,226)],ice,4 if k%10==0 else 2)
        tx(565,f"{round(1670/3.6*tm):,}".replace(',','.'),103,gold)
        tx(674,'METRE',37)
        tx(953,'464 m/s  ×  5 s  ≈  2,32 km',39)
    if i==5:
        globe(im,360,1240,825,710+170*u)
        tx(192,'5 SANİYEDE',62)
        tx(313,'2,32 km',102,gold)
        d.line((85,647,635,647),night,22)
        d.line((85,647,635,647),ice,6)
        for xx in (85,635):dot(xx,647,12,ice)
        dot(85+550*e,647,19,gold)
        tx(935,'≈ 2.319 metre',55)
    if i==6:
        tx(154,'Yaklaşık',44);tx(235,'22 futbol sahası',66,gold)
        for k in range(22):
            row=next(j for j,l in enumerate([6,11,17,22]) if k<l)
            x=61+100*(k-[0,6,11,17][row])+50*(row%2);y=350+115*row
            d.rounded_rectangle((x,y,x+92,y+65),4,'#118460' if k<min(1,2*e)*22 else '#173649')
            d.rectangle((x+4,y+5,x+88,y+60),outline='#dcffee',width=2)
            d.line((x+46,y+5,x+46,y+60),'#dcffee',2)
            d.ellipse((x+38,y+24,x+54,y+40),outline='#dcffee')
            for z in [4,74]:d.rectangle((x+z,y+17,x+z+14,y+48),outline='#dcffee')
        tx(885,'22 × 105 m = 2.310 m',41,ice)
        tx(957,'Modelde saha boyu 105 metre.',31)
    tx(75,'P R O M P T L A B     /     F İ Z İ K',21,ice)
    if i==0:return im
    sub=sc['sub']
    if len(sub)==2:sub=sub[0] if u<.51 else sub[1]
    else:sub=sub[0]
    d.rounded_rectangle((35,1044,685,1149),25,night,outline='#385577',width=2)
    tx(1094,sub,41,white,limit=612)
    d.rounded_rectangle((48,1184,672,1190),3,'#223b51')
    d.rounded_rectangle((48,1184,49+623*t/sum(x['dur'] for x in scenes),1190),3,ice)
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
