from pathlib import Path
import csv, hashlib, io, json, os, tempfile, secrets
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.background import BackgroundTask
from . import handoff, captions as subtitle_tracks
from . import core as c

@asynccontextmanager
async def startup(_):
    c.init()
    yield

web=Path(__file__).resolve().parent.parent/'web'
app=FastAPI(title="MediaFactory",lifespan=startup)
app.mount('/static',StaticFiles(directory=web),name='static')

@app.middleware('http')
async def local_guard(req: Request,call_next):
    from fastapi.responses import JSONResponse
    host=req.headers.get('host','').split(':')[0]
    if host not in {'localhost','127.0.0.1','testserver'}:
        return JSONResponse({'detail':'This profile requires a loopback host.'},403)
    token=os.environ.get('MEDIA_AUTH_TOKEN')
    if token and not secrets.compare_digest(req.cookies.get('media_token','').encode(),token.encode()) and req.url.path not in ('/','/auth','/static/style.css','/static/app.js'):
        return JSONResponse({'detail':'Sign in with local operator token.'},401)
    if req.method not in ('GET','HEAD','OPTIONS'):
        origin=req.headers.get('origin')
        if (origin and origin not in {f"http://{req.headers.get('host')}",f"https://{req.headers.get('host')}"}) or req.headers.get('sec-fetch-site') in ('cross-site','same-site'):
            return JSONResponse({'detail':'Cross-origin write denied.'},403)
        try: too_big=int(req.headers.get('content-length',0))>c.MAX_BYTES+65536
        except ValueError: too_big=True
        if too_big:return JSONResponse({'detail':'Request exceeds local size limit.'},413)
    response=await call_next(req)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Content-Security-Policy']="default-src 'self'; media-src 'self'; img-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'"
    return response

@app.exception_handler(ValueError)
async def invalid(_,ex):
    from fastapi.responses import JSONResponse
    return JSONResponse({'detail':str(ex)[:300]},422)

@app.exception_handler(KeyError)
async def missing(_,_ex):
    from fastapi.responses import JSONResponse
    return JSONResponse({'detail':'Resource not found'},404)

@app.get('/')
def home():return FileResponse(web/'index.html')

@app.post('/auth')
def auth(token: str=Form(...)):
    from fastapi.responses import RedirectResponse
    required=os.environ.get('MEDIA_AUTH_TOKEN')
    if required and not secrets.compare_digest(token.encode(),required.encode()):raise HTTPException(401)
    resp=RedirectResponse('/',303)
    if required:
        resp.set_cookie('media_token',token,httponly=True,samesite='strict',max_age=3600)
    return resp

class Campaign(BaseModel):
    name: str=Field(min_length=2,max_length=75)
    audience: str=Field(min_length=1,max_length=120)
    cta: str=Field(min_length=1,max_length=80)
    color: str=Field(pattern=r'^[0-9a-fA-F]{6}$')
    language: str=Field(pattern=r'^(ru|en)$')
    aspect: str=Field(pattern=r'^(9:16|16:9|1:1)$')
    duration: int=Field(ge=4,le=30)
    font: str='DejaVu Sans Bold'
    logo_id: str|None=None

class RenderRequest(BaseModel):
    campaign: str
    configs: list[dict]=Field(min_length=1,max_length=12)

def config(req):
    campaign=c.lookup('campaign',req.campaign)
    return [{**p,'color':campaign['color'],'aspect':campaign['aspect'],'logo_id':campaign.get('logo_id')} for p in req.configs]

@app.get('/campaigns')
def campaigns():return c.listing('campaign')

@app.post('/campaigns')
def create_campaign(data:Campaign):
    if data.font!='DejaVu Sans Bold':raise ValueError('Use the bundled licensed font')
    if any(not value.strip() for value in (data.name,data.audience,data.cta)):
        raise ValueError('Заполните название, аудиторию и призыв.')
    if data.logo_id:
        logo=c.lookup('asset',data.logo_id)
        if logo['kind']!='image' or not logo['approved']:raise ValueError('Выберите логотип с подтверждёнными правами.')
    return c.put('campaign',data.model_dump())

@app.get('/assets')
def list_assets():return [c.public_asset(a) for a in c.listing('asset')]

@app.get('/assets/{id}/thumb')
def asset_thumb(id:str):
    a=c.lookup('asset',id); f=c.ROOT/('thumb-'+a['key']+'.jpg')
    if not f.is_file():raise HTTPException(404)
    return FileResponse(f,media_type='image/jpeg')

@app.post('/assets')
async def upload(file:UploadFile=File(...),source:str=Form(...),rights:str=Form(...),approved:bool=Form(False)):
    if not source.strip() or not rights.strip():raise ValueError('Source and license are required')
    total=0
    try:
        with tempfile.NamedTemporaryFile(prefix='incoming-',dir=c.ROOT,delete=False) as f:
            path=Path(f.name)
            while block:=await file.read(128*1024):
                total+=len(block)
                if total>c.MAX_BYTES:raise HTTPException(413)
                f.write(block)
        return c.public_asset(await run_in_threadpool(c.register,path,file.filename or 'asset',source,rights,approved))
    finally:
        if 'path' in locals():path.unlink(missing_ok=True)
        await file.close()

@app.post('/scripts/validate')
def validate(req:RenderRequest):return [c.validate(p) for p in config(req)]

@app.post('/previews')
def preview(req:RenderRequest):return c.enqueue(req.campaign,config(req)[:1],True)

@app.post('/renders/batch')
def render(req:RenderRequest):return c.enqueue(req.campaign,config(req))

@app.get('/renders')
def queue():return c.listing('job')

@app.get('/renders/{id}')
def state(id:str):return c.lookup('job',id)

@app.post('/renders/{id}/cancel')
def cancel(id:str):
    c.lookup('job',id)
    if not c.cancel(id):raise HTTPException(409,'Only queued/rendering jobs can be cancelled.')
    return c.lookup('job',id)

@app.post('/renders/{id}/retry')
def retry(id:str):
    c.retry(id)
    return c.lookup('job',id)

class Revision(BaseModel):
    # Older local scripts may omit this. The UI always sends the version it showed.
    expected_seal: str | None=Field(default=None,pattern=r"^[a-f0-9]{64}$")

class Review(Revision):
    approved: bool

class Captions(Revision):
    captions: str=Field(min_length=5,max_length=8192)

def review_state(id,data):
    job=c.lookup('job',id)
    if job['status']!='ready':raise HTTPException(409)
    if data.expected_seal is not None and data.expected_seal != job['seal']:
        raise HTTPException(409,'Версия уже изменилась. Откройте ролик заново.')
    return job

def verify_delivery(job, output=None):
    try:
        return handoff.check(c.folder(job['id']),job['seal'],output)
    except (OSError,ValueError,KeyError) as exc:
        c.change(job['id'],{'review':'pending'},'ready')
        raise HTTPException(409,'Файлы расходятся с манифестом или созданы до контроля версий. Нужен новый рендер.') from exc

@app.post('/artifacts/{id}/captions')
def edit_captions(id:str,data:Captions):
    with handoff.lock(id):
        return save_captions(id,data)

def save_captions(id,data):
    j=review_state(id,data)
    duration=sum(p['seconds'] for p in j['config']['scenes'])
    srt,vtt=subtitle_tracks.tracks(data.captions,duration)
    f=c.folder(id)
    spec=verify_delivery(j)
    # Revoke first: even an interrupted edit must never leave the old approval live.
    c.change(id,{'review':'pending'},'ready')
    handoff.write(f/'captions.srt',srt.encode('utf8'))
    handoff.write(f/'captions.vtt',vtt.encode('utf8'))
    spec['caption_revision']+=1
    for ext in ('srt','vtt'):
        name='captions.'+ext
        digest=hashlib.sha256((f/name).read_bytes()).hexdigest()
        spec['file_sha256'][name]=spec['subtitle_hashes'][ext]=digest
    c.change(id,{'seal':handoff.save_manifest(f,spec)},'ready')
    return c.lookup('job',id)

@app.post('/artifacts/{id}/approve')
def approve(id:str,data:Review):
    with handoff.lock(id):
        j=review_state(id,data)
        if data.approved:
            if not j['qc']['passed'] or j['config']['preview']:
                raise HTTPException(409,'Approve only a QC-passing full export.')
            verify_delivery(j)
        c.change(id,{'review':'approved' if data.approved else 'rejected'},'ready')
        return c.lookup('job',id)

@app.get('/artifacts/{id}/preview')
def view(id:str):
    if c.lookup('job',id)['status']!='ready':raise HTTPException(409)
    return FileResponse(c.folder(id)/'video.mp4',media_type='video/mp4')

@app.get('/artifacts/{id}/thumbnail')
def thumbnail(id:str):
    if c.lookup('job',id)['status']!='ready':raise HTTPException(409)
    return FileResponse(c.folder(id)/'thumb.jpg',media_type='image/jpeg')

@app.get('/artifacts/{id}/captions')
def captions(id:str,format:str='vtt'):
    if c.lookup('job',id)['status']!='ready':raise HTTPException(409)
    if format not in ('srt','vtt'):raise HTTPException(422)
    return FileResponse(c.folder(id)/('captions.'+format),media_type='text/vtt' if format=='vtt' else 'text/plain')

@app.get('/artifacts/{id}/download')
def download(id:str,expected_seal:str|None=None):
    with handoff.lock(id):
        j=c.lookup('job',id)
        if expected_seal is not None and j['seal'] != expected_seal:
            raise HTTPException(409,'Версия уже изменилась. Откройте ролик заново.')
        if j['status']!='ready' or j['review']!='approved':
            raise HTTPException(409,'Approve before export.')
        f=c.folder(id)
        with tempfile.NamedTemporaryFile(dir=f,suffix='.tmp',delete=False) as scratch:
            tmp=Path(scratch.name)
        try:
            verify_delivery(j,tmp)
            return FileResponse(tmp,media_type='application/zip',filename='mediafactory-'+id[:8]+'.zip',
                                background=BackgroundTask(tmp.unlink,missing_ok=True))
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise

@app.post('/metrics/import')
async def import_metrics(file:UploadFile=File(...)):
    blob=await file.read(65537)
    if len(blob)>65536:raise HTTPException(413)
    parsed=[]
    data=csv.DictReader(io.StringIO(blob.decode('utf-8-sig')))
    if data.fieldnames != ['platform','views']:
        raise ValueError('CSV: нужны колонки platform,views и хотя бы одна строка.')
    for row in data:
        if len(parsed)>=500 or None in row or not (row.get('platform') or '').strip() or not (row.get('views') or '').isdecimal() or len(row['views'])>15:raise ValueError('CSV columns: platform,views (nonnegative integer)')
        parsed.append({'platform':row['platform'][:40],'views':int(row['views'])})
    if not parsed:raise ValueError('CSV: нет строк для импорта.')
    with c.db() as conn:
        conn.executemany("INSERT INTO stats(data) VALUES (?)",[(json.dumps(r),) for r in parsed])
    return {'imported':len(parsed)}

@app.get('/metrics')
def metrics():
    j=c.listing('job'); ready=[x for x in j if x['status']=='ready']
    with c.db() as conn: stats=[json.loads(r[0]) for r in conn.execute('SELECT data FROM stats LIMIT 500')]
    return {'jobs':len(j),'ready':len(ready),'failed':sum(i['status']=='failed' for i in j),'api_cost':0,'bytes':sum(x['qc']['bytes'] for x in ready),'render_seconds':[x['seconds'] for x in ready],'owned_publications':stats}

class Narration(BaseModel):
    text: str=Field(min_length=1,max_length=220)

@app.post('/assets/voice')
def synthesize(data:Narration):
    from .speech import synthesize
    return c.public_asset(synthesize(data.text))

@app.post('/assets/{id}/transcribe')
def transcript(id:str):
    from .speech import transcript
    try:return transcript(c.lookup('asset',id))
    except ImportError:raise HTTPException(503,'Install the optional English speech profile; manual subtitles are available.')
