"""Make a 65-second silent walkthrough from actual QA screenshots and an example MP4."""
import subprocess,tempfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
paths=Path('docs')
font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
slides=[('01-campaign.png','01 / Set the campaign and video format',10,0),('02-storyboard.png','02 / Edit three scenes and validate the script',12,420),('03-review.png','03 / Preview and check dimensions, audio and duration',12,1180),('05-batch-contact-sheet.jpg','04 / Check twelve rendered variants before release',13,0)]
def run(xs):
 subprocess.run(['ffmpeg','-nostdin','-v','error',*xs],check=True)
with tempfile.TemporaryDirectory() as tmp:
 dest=Path(tmp); plan=[]
 for i,(name,title,sec,top) in enumerate(slides):
    raw=Image.open(paths/name).convert('RGB')
    tile=raw.crop((0,min(top,raw.height-1),raw.width,min(top+840,raw.height)))
    tile.thumbnail((1230,598))
    canv=Image.new('RGB',(1280,720),'#12232c');d=ImageDraw.Draw(canv)
    d.text((30,21),title,font=ImageFont.truetype(font,30),fill='#c8f0e6')
    canv.paste(tile,((1280-tile.width)//2,84));image=dest/f'{i}.jpg';canv.save(image)
    name2=f'{i}.mp4'
    run(['-loop','1','-framerate','30','-i',str(image),'-t',str(sec),'-c:v','libx264','-pix_fmt','yuv420p','-threads','2','-y',str(dest/name2)])
    plan.append(name2)
 sample=paths/'examples/variant-1-video.mp4'
 run(['-i',str(sample),'-vf','scale=404:718,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0x12232c,setsar=1,format=yuv420p','-an','-r','30','-c:v','libx264','-threads','2','-y',str(dest/'sample.mp4')])
 plan.append('sample.mp4')
 f=dest/'list.txt';f.write_text(''.join(f"file {p}\n" for p in plan))
 run(['-f','concat','-safe','1','-i',str(f),'-c','copy','-movflags','+faststart','-y',str(paths/'walkthrough.mp4')])
