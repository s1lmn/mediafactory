"""Build a reproducible motion asset, render the 12-project fixture, validate QC."""
import argparse, json, os, statistics, subprocess, time, shutil
from pathlib import Path
from mediafactory import core as c
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args()
args.out.mkdir(parents=True,exist_ok=True)
a=args.out/'synthetic-source.mp4'
c.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=0x1b3140:size=360x640:rate=30',
       '-f','lavfi','-i','color=c=0x569590:size=90x90:rate=30',
       '-filter_complex_threads','1','-filter_complex',"overlay=x='135+100*sin(t*1.5)':y='120+65*cos(t*2)'",
       '-t','3','-c:v','libx264','-threads','1','-y',str(a)],30)
c.init()
asset=c.register(a,'Northline motion tile (synthetic)','Procedurally generated FFmpeg shapes','Project-generated geometry; CC0',True)
campaign=c.put('campaign',{'name':'Northline Tools','audience':'DIY teams','cta':'Compare setups','color':'172B36','language':'ru','aspect':'9:16','duration':18})
messages=[
 ('Точный рез без спешки','Выберите нужный режим','Сравните модели Northline'),
 ('A smaller workshop','Set the right mode','Compare Northline models'),
 ('Чистый верстак за минуту','Крепление остаётся на месте','Выберите свою сборку'),
 ('Make room for the work','Keep the fixture in place','Pick the right setup'),
 ('Три уровня освещения','Свет остаётся мягким','Сравните варианты'),
 ('Three lighting levels','Keep the light soft','Compare your options'),
]
configs=[{'template': c.TEMPLATES[k%3], 'lang':'ru' if k%2==0 else 'en','color':'172B36','aspect':'9:16','asset_id':asset['id'],'scenes':[{'text':s,'seconds':6} for s in (messages[k%len(messages)] if k<6 else (*messages[k%len(messages)][:2], 'Откройте спецификацию' if k%2==0 else 'Explore the specification'))]} for k in range(12)]
start=time.monotonic()
ids=c.enqueue(campaign['id'],configs)['jobs']; deadline=start+390
while time.monotonic()<deadline:
    states=[c.lookup('job',i) for i in ids]
    if all(x['status'] not in ('queued','rendering') for x in states):break
    time.sleep(.2)
else:raise SystemExit('Batch timed out')
wall=time.monotonic()-start
if any(x['status']!='ready' or not x['qc']['passed'] for x in states):
    raise SystemExit(json.dumps(states,ensure_ascii=False))
summary=[]
for k,x in enumerate(states,1):
    f=c.folder(x['id'])
    item={'variant':k, 'template':x['config']['template'],'language':x['config']['lang'],'render_seconds':x['seconds'],**x['qc']}
    assert item['width']==1080 and item['height']==1920 and item['fps']=='30/1'
    assert item['video_codec']=='h264' and item['audio_codec']=='aac'
    summary.append(item)
    selection=(1,5,9)
    if k in selection:
        for filename in ('manifest.json','captions.srt','video.mp4'):
            shutil.copy2(f/filename,args.out/f'variant-{k}-{filename}')
    sheet=args.out/f'variant-{k}-contact.jpg'
    c.run(['ffmpeg','-v','error','-threads','1','-i',str(f/'video.mp4'),'-vf','fps=2/5,scale=145:258,tile=6x1','-frames:v','1','-threads','1','-y',str(sheet)],35)
times=[x['seconds'] for x in states]
meta={'fixture':'12 synthetic 18-second phone videos','external_api_cost_rub':0,'batch_seconds':round(wall,2),
      'p50_render_seconds':statistics.median(times),'p95_render_seconds':statistics.quantiles(times,n=20,method='inclusive')[18],
      'cpu_count':os.cpu_count(),'total_bytes':sum(x['bytes'] for x in summary),'variants':summary}
(args.out/'batch-report.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in meta.items() if k!='variants'},ensure_ascii=False))
