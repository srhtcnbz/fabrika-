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
        if i in (0,1,2,3,5) and (130<y<315 or y>=720 and y<1000 or y==646 or y==565 or y==490 or y==555 or y==1030):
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
    if i==0:
        if u<.58:
            p=u/.58
            globe(im,360,int(650+300*p**3),int(284+405*p**3),-720+940*p)
            if p>.55:
                d.line((85,650,635,650),gold,7)
                dot(110+500*(p-.55)/.45,650,17,white)
            tx(183,'Dünya 5 saniye',61)
            tx(266,'DURSA…' if p<.7 else 'DURDU!',77,gold)
            tx(1040,'Ekvator  •  464 m/s' if p<.7 else 'Zemin  •  0 m/s',43,ice)
        elif local<sc['dur']:
            g=(u-.58)/.42
            globe(im,360,1460,800,220)
            tx(199,'Sen durur musun?',62,gold)
            tx(306,'',45)
            d.line((40,705,680,705),white,8)
            xx=138+410*g
            for yy in range(5):
                d.line((max(45,xx-250),527+yy*24,xx-65,527+yy*24),ice,4)
            dot(xx+16,484,30,gold)
            d.line((xx+14,525,xx-12,606),gold,42)
            d.line((xx-64,579,xx+13,540,xx+75,567),gold,21)
            d.line((xx-80,659,xx-11,598,xx+37,679),gold,24)
            arrow(xx-36,407,xx+82,gold)
            tx(933,'Sen ilerliyorsun.',55,ice)
    if i==1:
        globe(im,360,630,int(285+160*e),220+470*u)
        tx(167,'Neden?',62)
        tx(254,'Ekvator’dasın.',61,ice)
        xx=144+402*u
        d.line((70,630,650,630),night,20)
        d.line((70,630,650,630),ice,8)
        d.line((70,630,xx,630),gold,10)
        ring=28+int(28*((t*2)%1))
        d.ellipse((xx-ring,630-ring,xx+ring,630+ring),outline=gold,width=4)
        dot(xx,630,25,night);dot(xx,630,16,gold)
        tx(490,'SEN',48,gold,xx)
        arrow(xx-46,570,xx+65,gold)
        tx(972,'Batıdan doğuya  →',45,gold)
    if i==2:
        tx(169,'Doğuya doğru',58)
        tx(267,'≈ 464 m/s',86,gold)
        globe(im,360,1200,812,570+600*u)
        tx(948,'',44)
        for k in range(10):
            xx=(t*470+k*195)%1030-210
            cy=646+12*k
            d.line((xx-240,cy,xx,cy),ice if k%2 else white,3)
        xx=110+435*u
        arrow(xx-62,550,xx+88,gold)
        dot(xx,612,23,night);dot(xx,612,16,gold)
        if u>.48:
            d.rounded_rectangle((38,740,682,880),22,night)
            tx(808,'1 saniyede 464 m',56,gold)
    if i==3:
        stop=min(1,local/.55)
        shift=int(14*math.sin(75*local)*max(0,1-abs(local-.55)*4))
        tx(192,'Dönüş' if stop<1 else 'Zemin durdu.',67,ice)
        globe(im,360+shift,1430,833,1170+180*stop)
        tx(332,'SEN   →   464 m/s',50,gold)
        xx=98+430*max(0,local-.55)/(sc["dur"]-.55)
        d.line((98,627,xx,627),ice,7)
        d.line((98,451,98,676),ice,6)
        for n in range(8):
            qx=xx-85-(n*39+t*240)%410
            sy=500+18*n
            d.line((qx-110,sy,qx,sy),gold if n%2 else ice,4)
        arrow(xx+55,550,xx+95+40*u,gold)
        def limb(x1,y1,x2,y2,width):
            d.line((xx+x1,y1,xx+x2,y2),gold,width)
            dot(xx+x2,y2,width/2,gold)
        tilt=math.sin(u*math.pi/2)*29
        limb(0,557,tilt,489,37)
        dot(xx+tilt+5,448,23,gold)
        limb(tilt,497,-30+tilt,542,14)
        limb(-30+tilt,542,-56,516,14)
        limb(tilt,497,tilt+31,532,15)
        limb(tilt+31,532,tilt+54,502,14)
        limb(0,556,-20-tilt,604,22)
        limb(-20-tilt,604,-24-tilt*2,655-tilt*2,19)
        limb(0,556,27+tilt,601-tilt,21)
        limb(27+tilt,601-tilt,34,655-tilt,18)
        d.line((55,668,665,668),gold if stop<1 else ice,9)
        for k in range(15):d.line((55+k*43+int(stop*86)%43,668,55+k*43+int(stop*86)%43,695),ice,3)
        tx(762,'ZEMİN   •   0 m/s' if stop==1 else 'ZEMİN   •   464 m/s',49,ice)

        if u>.52:tx(911,'EYLEMSİZLİK',54)
    if i==4:
        tm=round(min(5,max(0,local-.2)),1)
        tx(158,'5 saniyede',59)
        tx(253,'ne kadar gidersin?',57,gold)
        dot(360+237*math.sin(tm*math.pi*.4),579-237*math.cos(tm*math.pi*.4),21,white)
        d.arc((118,337,602,821),0,360,'#213753',14)
        d.arc((118,337,602,821),-90,-90+72*tm,gold,14)
        for k in range(50):
            angle=k*math.pi/25
            d.line([(360+l*math.sin(angle),579-l*math.cos(angle)) for l in (207 if k%10==0 else 217,226)],ice,4 if k%10==0 else 2)
        tx(555,('%0.1f'%tm).replace('.',','),116)
        tx(660,'SANİYE',37,ice)
        tx(908,('%.2f km'%(tm*.464)).replace('.',','),68,gold)
        for k in range(5):
            x1=68+k*119
            d.rounded_rectangle((x1,978,x1+103,998),9,'#233550')
            if tm>k:d.rounded_rectangle((x1,978,x1+max(2,int(103*min(1,tm-k))),998),9,gold)
    if i==5:
        globe(im,360,1620,865,730)
        tx(163,'464 m/s × 5 s',56)
        tx(295,'2.320 metre',82,gold)
        tx(438,'≈ 2,32 km',57,ice)
        for k in range(6):
            x=86+k*109
            d.line((x,647,x,696),white,4)
            tx(748,f'{k} s',33,white,x)
        d.line((86,670,631,670),white,6)
        d.line((86,670,86+545*min(1,2*u),670),gold,12)
        dot(86+545*min(1,2*u),670,18,gold)
        tx(585,'0',35,white,85)
        tx(585,'2,32 km',39,gold,560)
        if u>.43:tx(952,'Kaç saha eder?',61)
    if i==6:
        count=min(22,int(1+u*44))
        tx(147,'FUTBOL SAHASI',44)
        tx(241,str(count)+' / 22',84,gold)
        for k in range(22):
            row=next(j for j,l in enumerate([6,11,17,22]) if k<l)
            x=61+100*(k-[0,6,11,17][row])+50*(row%2);y=350+115*row
            d.rounded_rectangle((x,y,x+92,y+65),4,'#088157' if k<count else '#102039')
            if k>=count:continue
            d.rectangle((x+4,y+5,x+88,y+60),outline='#ffffff',width=3)
            d.line((x+46,y+5,x+46,y+60),'#dcffee',2)
            d.ellipse((x+38,y+24,x+54,y+40),outline='#dcffee')
            for z in [4,74]:d.rectangle((x+z,y+17,x+z+14,y+48),outline='#dcffee')
        tx(869,'2.320 m ÷ 105 m',55,ice)
        tx(964,'≈ 22,1 saha' if count==22 else 'Her biri 105 m',55,gold)
    tx(75,'P R O M P T L A B     /     F İ Z İ K',21,ice)
    if i==6 and u>.75:
        d.rounded_rectangle((32,430,688,758),34,night,outline=gold,width=4)
        tx(532,'Dünya durdu.',69)
        tx(641,'Sen durmadın.',71,gold)
        
        return im
    if i in (0,1,2,5,6):return im
    if i in (3,4):
        d.rounded_rectangle((45,1025,675,1186),26,night,outline='#416384',width=2)
        tx(1073,'Net kuvvet sıfırsa' if i==3 else 'Sürtünme ve hava',52,white,limit=592)
        tx(1138,'hızın değişmez.' if i==3 else 'direnci yok.',52,ice,limit=592)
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