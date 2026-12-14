"""Render a 12-second example through MediaFactory (not the load fixture).
Requires FFmpeg, DejaVu Sans and Pillow. Use a fresh MEDIA_ROOT.
The imaginary brand and geometric product artwork have no external inputs.
"""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from PIL import Image, ImageDraw, ImageFont

def make_source(directory):
    W,H=450,800
    font = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    src = directory/'lamp-source.mp4'
    proc=subprocess.Popen(['ffmpeg','-v','error','-y','-threads','1',
             '-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-',
             '-an','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p',str(src)],stdin=subprocess.PIPE)
    assert proc.stdin
    for frame in range(120):
        chapter=frame//40; t=(frame%40)/39
        clay=[('#362d2b','#fab982','#9b5742'),('#1e3534','#aed5ac','#507c63'),('#2b263d','#dfbbe6','#795774')][chapter]
        bg,light,metal=clay
        img=Image.new('RGB',(W,H),bg); d=ImageDraw.Draw(img)
        for k in range(40):
            y=(20*k+int(5*t))%H
            d.line((0,y,W,y),fill=metal,width=1)
        bx=216; by=295
        joint=(bx-14,214)
        pivot=(0.45,0.28+t*.6,0.83)[chapter]
        bulb=(joint[0]+round(85*math.sin(pivot)),joint[1]-round(85*math.cos(pivot)))
        d.rounded_rectangle((47,42,403,354),radius=18,fill=bg,outline=light,width=2)
        d.text((62,57),'NORTHLINE / 01',font=ImageFont.truetype(font,15),fill=light)
        d.text((62,317),('01 / МЯГКИЙ СВЕТ','02 / НАКЛОН','03 / ЯРКИЙ СВЕТ')[chapter],font=ImageFont.truetype(font,13),fill=light)
        d.ellipse((bx-76,by-11,bx+70,by+12),fill=metal,outline=light,width=2)
        d.line([(bx,by),(bx-14,214),bulb], fill=light,width=(10 if chapter!=1 else 14),joint='curve')
        d.ellipse((bx-22,206,bx-6,222),fill=metal,outline=light,width=2)
        d.polygon([(bulb[0]-34,bulb[1]-13),(bulb[0]+35,bulb[1]+4),(bulb[0]+23,bulb[1]+34),(bulb[0]-40,bulb[1]+18)],fill=metal,outline=light,width=3)
        if chapter!=1:
            for k in range(2 if chapter==0 else 5):
                x=bulb[0]+k*13-27
                d.line((x,bulb[1]+36,x+5+k*5,bulb[1]+74),fill=light,width=2)
        d.text((55,728),'Оригинальный макет · демопродукт',font=ImageFont.truetype(font,13),fill=light)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait()!=0: raise RuntimeError('failed to create visual source')
    audio=directory/'lamp-bed.wav'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',
      "aevalsrc=0.055*(sin(2*PI*146.832*t)+0.5*sin(2*PI*220*t)+0.28*sin(2*PI*293.665*t))*(0.62+0.38*cos(PI*t)):s=48000:d=12",
      '-af','afade=t=in:st=0:d=0.4,afade=t=out:st=11.2:d=0.8',str(audio)],check=True)
    return src,audio

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='mf-showcase-') as name:
        w=Path(name)
        os.environ['MEDIA_ROOT']=str(w/'state')
        from mediafactory import core as c
        s,a=make_source(w)
        c.init()
        base=c.register(s,'Northline lamp / three views','Original procedural artwork','Project-generated artwork',True)
        music=c.register(a,'Northline lamp / bed','Original procedural soundtrack','Project-generated soundtrack',True)
        campaign=c.put('campaign',{'name':'Northline / настольный свет','audience':'Домашняя студия','cta':'Посмотрите движение','color':'362d2b','language':'ru','aspect':'9:16','duration':12})
        config={'template':'showcase','lang':'ru','color':'362d2b','aspect':'9:16','asset_id':base['id'],'music_id':music['id'],
                'scenes':[{'text':'Мягкий свет на столе','seconds':4},{'text':'Наклон одним движением','seconds':4},{'text':'Посмотрите движение','seconds':4}]}
        job=c.enqueue(campaign['id'],[config])['jobs'][0]
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            state=c.lookup('job',job)
            if state['status']=='ready': break
            if state['status']=='failed': raise RuntimeError(state.get('error'))
            time.sleep(.2)
        else: raise TimeoutError('render did not complete')
        qc=state['qc']
        assert qc['passed'] and qc['width']==1080 and qc['height']==1920 and qc['duration']==12
        for f in ('video.mp4','captions.srt','manifest.json','thumb.jpg'):
            shutil.copyfile(c.folder(job)/f,args.out/f)
        print(json.dumps(qc,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
