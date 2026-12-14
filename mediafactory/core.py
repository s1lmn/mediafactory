"""Local, deterministic video pipeline. No external services."""
import json, os, sqlite3, subprocess, time, uuid, threading, re, hashlib, shutil, signal
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from . import handoff

ROOT=Path(os.environ.get("MEDIA_ROOT","var/mediafactory")).resolve()
ROOT.mkdir(parents=True,exist_ok=True)
DB=ROOT/"state.sqlite3"
FONT=os.environ.get("MEDIA_FONT","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
TEMPLATES=("showcase","explainer","kinetic")
MAX_BYTES=25*1024*1024
POOL=ThreadPoolExecutor(max_workers=2)
BLACK_RE=re.compile(r"black_duration:([0-9.]+)")
FONT_COLOR=re.compile(r"^[0-9A-Fa-f]{6}$")

def db():
    conn=sqlite3.connect(DB,timeout=8)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS campaign(id TEXT PRIMARY KEY,data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS asset(id TEXT PRIMARY KEY,data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS job(id TEXT PRIMARY KEY,batch TEXT,campaign TEXT,config TEXT,status TEXT,seconds REAL,attempt INTEGER DEFAULT 1,error TEXT,review TEXT DEFAULT 'pending',qc TEXT);
        CREATE TABLE IF NOT EXISTS stats(id INTEGER PRIMARY KEY,data TEXT NOT NULL);
        """)
        if 'progress' not in {row['name'] for row in c.execute('PRAGMA table_info(job)')}:c.execute('ALTER TABLE job ADD COLUMN progress INTEGER NOT NULL DEFAULT 0')
        if 'seal' not in {row['name'] for row in c.execute('PRAGMA table_info(job)')}:
            c.execute('ALTER TABLE job ADD COLUMN seal TEXT')
            # An old approval has no record of the approved file contents.
            c.execute("UPDATE job SET review='pending' WHERE review='approved'")
        c.execute("UPDATE job SET status='failed',error='Worker interrupted; retry this job' WHERE status IN ('queued','rendering')")

def put(table,data):
    assert table in ('campaign','asset')
    id=uuid.uuid4().hex
    with db() as c:c.execute(f"INSERT INTO {table} VALUES (?,?)",(id,json.dumps(data,ensure_ascii=False)))
    return {'id':id,**data}

def lookup(table,id):
    assert table in ('campaign','asset','job')
    with db() as c:
        r=c.execute(f"SELECT * FROM {table} WHERE id=?",(id,)).fetchone()
    if not r:raise KeyError(id)
    if table=='job':
        d=dict(r); d['config']=json.loads(d['config']);d['qc']=json.loads(d['qc']) if d['qc'] else None
        return d
    return {'id':r['id'],**json.loads(r['data'])}

def listing(table):
    assert table in ('campaign','asset','job')
    with db() as c: ids=[r[0] for r in c.execute(f"SELECT id FROM {table} ORDER BY rowid DESC LIMIT 500")]
    return [lookup(table,i) for i in ids]

def validate(config):
    p={k:config[k] for k in ('template','lang','color','aspect','scenes','asset_id','audio_id','music_id','logo_id') if k in config}
    if p.get('template') not in TEMPLATES:raise ValueError("Unknown template")
    if p.get('aspect','9:16') not in ('9:16','16:9','1:1'):raise ValueError("Unknown aspect")
    if p.get('lang') not in ('ru','en'):raise ValueError("Choose ru or en")
    if not FONT_COLOR.fullmatch(p.get('color','')):raise ValueError("Use six hex digits for color")
    scenes=p.get('scenes')
    if not isinstance(scenes,list) or not 1<=len(scenes)<=6:raise ValueError("Choose 1–6 scenes")
    for s in scenes:
        if not isinstance(s,dict) or not isinstance(s.get('text'),str) or len(s['text'])>72 or not s['text'].strip():raise ValueError("Scene text 1–72 chars")
        if any(ord(ch)<32 for ch in s['text']):raise ValueError("No control characters")
        n=s.get('seconds')
        if type(n) is not int or not 2<=n<=15:raise ValueError("Scene length is 2–15 seconds")
    p['scenes']=[{'text':s['text'],'seconds':s['seconds']} for s in scenes]
    total=sum(s['seconds'] for s in scenes)
    if not 4<=total<=30:raise ValueError("Total duration is 4–30 seconds")
    for k in ['asset_id','audio_id','music_id','logo_id']:
        if p.get(k):
            a=lookup('asset',p[k])
            if k in ('audio_id','music_id') and a['kind']!='audio':raise ValueError("Audio track required")
            if k=='logo_id' and a['kind']!='image':raise ValueError("Logo image required")
            if k=='asset_id' and a['kind']=='audio':raise ValueError("Visual asset required")
            if not a['approved']:raise ValueError("Rights approval required")
    return p

def run(args,timeout=95):
    x=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
    if x.returncode:raise ValueError((x.stderr or "Media process failed")[-650:])
    return x.stdout,x.stderr

def probe(file):
    x,_=run(['ffprobe','-v','error','-protocol_whitelist','file,pipe','-show_format','-show_streams','-of','json',str(file)],8)
    return json.loads(x)

def register(file,name,source,license_text,approved):
    if not 0<file.stat().st_size<=MAX_BYTES:raise ValueError("File exceeds local size limit")
    info=probe(file); streams=info.get('streams',[])
    v=next((s for s in streams if s['codec_type']=='video'),None)
    a=next((s for s in streams if s['codec_type']=='audio'),None)
    if len(streams)>3:raise ValueError("Too many streams")
    if not a and not v:raise ValueError("Expected audio, image, or video")
    if v and (v.get('width',0)>4096 or v.get('height',0)>4096 or v.get('codec_name') not in ('png','mjpeg','webp','h264','vp8','vp9','hevc','av1')):raise ValueError("Unsupported video dimensions/codec")
    fm=info.get('format',{}); dur=float(fm.get('duration') or 0)
    if dur>120:raise ValueError("Asset is longer than 2 minutes")
    key=uuid.uuid4().hex; dest=ROOT/('asset-'+key)
    shutil.move(file,dest)
    try:
        if v:
            run(['ffmpeg','-v','error','-nostdin','-protocol_whitelist','file,pipe','-i',str(dest),'-threads','1','-frames:v','1','-vf','scale=220:-2','-y',str(ROOT/('thumb-'+key+'.jpg'))],10)
        return put('asset',dict(name=Path(name).name[:150],source=source[:180],license=license_text[:180],approved=approved,kind='audio' if not v else ('image' if not dur else 'video'),duration=dur,width=v.get('width') if v else None,height=v.get('height') if v else None,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),key=key))
    except Exception:
        dest.unlink(missing_ok=True)
        (ROOT/('thumb-'+key+'.jpg')).unlink(missing_ok=True)
        raise

def public_asset(a):
    return {k:v for k,v in a.items() if k!='key'}

def folder(id):
    if not re.fullmatch('[0-9a-f]{32}',id):raise ValueError("Invalid job")
    return ROOT/id

def clock(t,separator=','):
    return f'{t//3600:02}:{(t//60)%60:02}:{t%60:02}{separator}000'

def change(id,fields,expected=None):
    assert set(fields)<= {'status','seconds','attempt','error','review','qc','progress','seal'}
    params=list(fields.values())+[id]
    sql="UPDATE job SET "+",".join(k+"=?" for k in fields)+" WHERE id=?"
    if expected is not None:sql+=" AND status=?";params.append(expected)
    with db() as c:return c.execute(sql,params).rowcount==1

def enqueue(campaign, configs,preview=False):
    if len(configs)>12 or not configs:raise ValueError("Batch limit 1–12")
    valid=[validate(x) for x in configs]
    batch=uuid.uuid4().hex; ids=[]
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        active=c.execute("SELECT COUNT(*) FROM job WHERE status IN ('queued','rendering')").fetchone()[0]
        if active+len(valid)>24:raise ValueError("Queue limit reached")
        for p in valid:
            id=uuid.uuid4().hex;ids.append(id)
            c.execute("INSERT INTO job(id,batch,campaign,config,status) VALUES(?,?,?,?,'queued')",(id,batch,campaign,json.dumps({**p,'preview':preview,'version':'ffmpeg-1'},ensure_ascii=False)))
    for id in ids:POOL.submit(render,id)
    return {'batch':batch,'jobs':ids}

def cancel(id):
    for stage in ('queued','rendering'):
        if change(id,dict(status='cancelled'),stage):return True
    return False

def retry(id):
    j=lookup('job',id)
    if j['attempt']>=3:raise ValueError("Retry limit reached")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        active=c.execute("SELECT COUNT(*) FROM job WHERE status IN ('queued','rendering')").fetchone()[0]
        if active>=24:raise ValueError("Queue limit reached")
        updated=c.execute("UPDATE job SET status='queued',attempt=attempt+1,error=NULL,progress=0 WHERE id=? AND status='failed' AND attempt<3",(id,))
        if updated.rowcount!=1:raise ValueError("Only failed jobs can retry")
    POOL.submit(render,id)

def process(cmd,id,timeout=90):
    p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,start_new_session=True)
    deadline=time.monotonic()+timeout
    while True:
        try:
            _,err=p.communicate(timeout=.35)
            if p.returncode:raise ValueError(err.decode(errors='replace')[-650:])
            return
        except subprocess.TimeoutExpired:
            if lookup('job',id)['status']=='cancelled' or time.monotonic()>deadline:
                os.killpg(p.pid,signal.SIGKILL);p.communicate()
                raise ValueError("Cancelled or render timed out")

def render(id):
    if not change(id,dict(status="rendering",progress=3),"queued"):return
    j=lookup('job',id); cfg=j['config']; f=folder(id); f.mkdir(exist_ok=True);start=time.monotonic();t=0
    try:
        from textwrap import fill
        aspect=cfg.get('aspect','9:16')
        if aspect not in ('9:16','16:9','1:1'):raise ValueError("Unknown aspect")
        dim={'9:16':(1080,1920),'16:9':(1920,1080),'1:1':(1080,1080)}[aspect]
        w,h=tuple(i//3 for i in dim) if cfg['preview'] and aspect!='1:1' else (dim if not cfg['preview'] else (360,360))
        # Local asset paths come only from the validated registry.
        asset=lookup('asset',cfg['asset_id']) if cfg.get('asset_id') else None
        audio=lookup('asset',cfg['audio_id']) if cfg.get('audio_id') else None
        music=lookup('asset',cfg['music_id']) if cfg.get('music_id') else None
        logo=lookup('asset',cfg['logo_id']) if cfg.get('logo_id') else None
        files=[];srt=[];vtt=['WEBVTT','']
        for i,s in enumerate(cfg['scenes']):
            n=s['seconds'];path=f/f'scene-{i}.mp4';files.append(path)
            txt=f/f'text-{i}.txt';txt.write_text(fill(s['text'],width=20),encoding='utf8')
            inputs=(['-loop','1'] if asset and asset['kind']=='image' else ['-stream_loop','-1'])+['-i',str(ROOT/('asset-'+asset['key']))] if asset else ['-f','lavfi','-i',f'color=c=0x{cfg["color"]}:s={w}x{h}:r=30']
            nfont=max(20,int(min(w,h)*{'showcase':.057,'explainer':.048,'kinetic':.062}[cfg['template']]));ybase=h*.57
            motion={'showcase':f'{ybase}+45*exp(-6*t)','explainer':f'{ybase}+12*sin(t*3)','kinetic':f'{ybase}+60*exp(-3*t)*cos(t*13)'}[cfg['template']]
            title=f"drawtext=fontfile={FONT}:textfile={txt}:expansion=none:fontcolor=white:fontsize={nfont}:x=(w-tw)/2:y={motion}:line_spacing=10:shadowcolor=black:shadowx=2:shadowy=3"
            preset={'showcase':('#F7B878',.44,.08),'explainer':('#73D9C1',.46,.14),'kinetic':('#A5A5FF',.48,.10)}
            accent,yr,xr=preset[cfg['template']]
            bar=f'drawbox=x={int(w*xr)}:y={int(h*yr)}:w={int(w*(1-2*xr))}:h={max(4,int(h*.006))}:color=0x{accent[1:]}:t=fill'
            plate=f'drawbox=x={int(w*.05)}:y={int(h*.5)}:w={int(w*.9)}:h={int(h*.30)}:color=0x0D1820@0.93:t=fill'
            rubric=f"drawtext=fontfile={FONT}:text=MF / {cfg['template'].upper()}:fontcolor=0x{accent[1:]}:fontsize={int(nfont*.48)}:x={int(w*.09)}:y={int(h*.52)}"
            bar=f'{bar},{plate},{rubric}'
            vf=f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps=30,setsar=1,format=yuv420p,{bar},{title},fade=t=in:st=0:d=0.18'
            fx=['-vf',vf]
            if logo:
                inputs+=['-loop','1','-i',str(ROOT/('asset-'+logo['key']))]
                size=int(min(w,h)*.125)
                fx=['-filter_complex_threads','1','-filter_complex',f'[0:v]{vf}[base];[1:v]scale={size}:{size}:force_original_aspect_ratio=decrease[logo];[base][logo]overlay=x=W-w-{int(w*.06)}:y={int(h*.06)}[out]','-map','[out]']
            process(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-protocol_whitelist','file,pipe','-filter_threads','1',*inputs,'-t',str(n),*fx,'-an','-c:v','libx264','-threads','2','-preset','ultrafast','-crf','23','-y',str(path)],id)
            srt.extend([str(i+1),clock(t)+' --> '+clock(t+n),s['text'],''])
            vtt.extend([clock(t,'.')+' --> '+clock(t+n,'.'),s['text'],''])
            t+=n
            change(id,{'progress':int(7+68*(i+1)/len(cfg['scenes']))},'rendering')
        concat=f/'concat.txt';concat.write_text(''.join(f"file scene-{i}.mp4\n" for i in range(len(files))))
        # A short voice-over should end, not repeat at every cut. Only music loops.
        def source(a, *, loop=False):
            return (['-stream_loop','-1'] if loop else [])+['-i',str(ROOT/('asset-'+a['key']))]
        audio_map='1:a'
        if audio and music:
            audio_args=[*source(audio),*source(music,loop=True),'-filter_complex_threads','1','-filter_complex',
              f'[1:a]aformat=channel_layouts=stereo,apad=whole_dur={t},atrim=duration={t},asplit=2[voice][side];[2:a]aformat=channel_layouts=stereo,volume=0.25,atrim=duration={t}[bg];[bg][side]sidechaincompress=threshold=0.03:ratio=8:attack=12:release=250[duck];[voice][duck]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-16:LRA=11:TP=-1.5[out]']
            audio_map='[out]'
        elif audio: audio_args=[*source(audio),'-af',f'atrim=duration={t},loudnorm=I=-16:LRA=11:TP=-1.5,apad=whole_dur={t}']
        elif music: audio_args=[*source(music,loop=True),'-af',f'atrim=duration={t},loudnorm=I=-16:LRA=11:TP=-1.5']
        else:audio_args=['-f','lavfi','-i','sine=frequency=198:sample_rate=48000','-af','volume=0.035']
        tmp=f/'working.mp4'; target=f/'video.mp4'
        process(['ffmpeg','-v','error','-nostdin','-protocol_whitelist','file,pipe','-f','concat','-safe','1','-i',str(concat),*audio_args,'-map','0:v','-map',audio_map,'-c:v','copy','-c:a','aac','-t',str(t),'-movflags','+faststart','-y',str(tmp)],id)
        tmp.replace(target)
        (f/'captions.srt').write_text('\n'.join(srt),encoding='utf8');(f/'captions.vtt').write_text('\n'.join(vtt),encoding='utf8')
        run(['ffmpeg','-v','error','-ss','0.4','-threads','1','-i',str(target),'-frames:v','1','-vf','scale=360:-2','-y',str(f/'thumb.jpg')],15)
        info=probe(target);v=next(s for s in info['streams'] if s['codec_type']=='video');au=next(s for s in info['streams'] if s['codec_type']=='audio')
        actual=float(info['format']['duration'])
        _, stderr=run(['ffmpeg','-hide_banner','-threads','1','-i',str(target),'-vf','scale=160:-2,blackdetect=d=0.4:pix_th=0.10','-af','volumedetect','-f','null','-'],30)
        clip=re.search(r'max_volume: ([\-0-9.]+) dB',stderr)
        black=[float(x) for x in BLACK_RE.findall(stderr)]
        qc=dict(width=v['width'],height=v['height'],fps=v.get('avg_frame_rate'),duration=actual,video_codec=v['codec_name'],audio_codec=au['codec_name'],bytes=target.stat().st_size,
                duration_delta=round(abs(t-actual),3),black_seconds=black,max_volume_db=float(clip[1]) if clip else None,
                passed=v['width']==w and v['height']==h and abs(actual-t)<=.2 and not black and (not clip or float(clip[1])<-.1))
        manifest={'job':id,'template':cfg['template'],'template_version':cfg['version'],'language':cfg['lang'],'preview':cfg['preview'],'scenes':cfg['scenes'],'asset_refs':[dict(sha256=a['sha256'],license=a['license']) for a in [asset,audio,music,logo] if a],'qc':qc,'render_seconds':round(time.monotonic()-start,3),'external_api_cost':0,'caption_revision':1,
                  'subtitle_hashes':{ext:hashlib.sha256((f/('captions.'+ext)).read_bytes()).hexdigest() for ext in ('srt','vtt')}}
        manifest['file_sha256']=handoff.file_hashes(f)
        seal=handoff.save_manifest(f,manifest)
        if not change(id,dict(status='ready',seconds=manifest['render_seconds'],qc=json.dumps(qc),progress=100,seal=seal), 'rendering'):
            shutil.rmtree(f,ignore_errors=True)
    except Exception as e:
        shutil.rmtree(f,ignore_errors=True)
        change(id,dict(status='failed',error=str(e).replace(str(ROOT),'[media]')[:720]),'rendering')
    finally:
        for item in f.glob('scene-*.mp4'):item.unlink(missing_ok=True)
        for item in f.glob('text-*.txt'):item.unlink(missing_ok=True)
        (f/'concat.txt').unlink(missing_ok=True)
