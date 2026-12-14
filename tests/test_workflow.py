import io
import tempfile
import time
import unittest
import wave
from pathlib import Path
from fastapi.testclient import TestClient
from mediafactory import core,api

class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        core.ROOT=Path(cls.temp.name)
        core.DB=core.ROOT/'test.sqlite3'
        cls.client=TestClient(api.app)
        cls.client.__enter__()
        cls.cmp=cls.client.post('/campaigns',json=dict(name='Northline',audience='DIY',cta='See details',color='172b36',language='ru',aspect='9:16',duration=4)).json()
    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None)
        cls.temp.cleanup()
    def payload(self):
        return dict(campaign=self.cmp['id'],configs=[dict(template='kinetic',lang='ru',scenes=[{'text':'Первый кадр','seconds':2},{'text':'Второй кадр','seconds':2}])])
    def wait(self,id):
        for _ in range(125):
            j=self.client.get('/renders/'+id).json()
            if j['status'] not in ('queued','rendering'):return j
            time.sleep(.12)
        self.fail('Render did not finish')
    def test_01_preview_and_publish_boundary(self):
        d=self.client.post('/previews',json=self.payload()).json()
        j=self.wait(d['jobs'][0]);self.assertEqual(j['status'],'ready',j)
        self.assertEqual(j['qc']['width'],360)
        self.assertTrue(j['qc']['passed'])
        self.assertEqual(self.client.post('/artifacts/'+j['id']+'/approve',json={'approved':True}).status_code,409)
        self.assertEqual(self.client.get('/artifacts/'+j['id']+'/download').status_code,409)
    def test_02_full_edit_approve_export(self):
        d=self.client.post('/renders/batch',json=self.payload()).json()
        id=d['jobs'][0];j=self.wait(id);self.assertEqual(j['status'],'ready',j)
        qc=j['qc'];self.assertEqual((qc['width'],qc['height'],qc['fps'],qc['video_codec'],qc['audio_codec']),(1080,1920,'30/1','h264','aac'))
        base='/artifacts/'+id
        self.assertEqual(self.client.get(base+'/download').status_code,409)
        self.assertEqual(self.client.post(base+'/captions',json={'captions':'1\n00:00:00,000 --> 00:00:02,000\nИсправлено\n'}).status_code,200)
        self.assertEqual(self.client.post(base+'/approve',json={'approved':True}).status_code,200)
        import zipfile
        z=zipfile.ZipFile(io.BytesIO(self.client.get(base+'/download').content))
        self.assertEqual(set(z.namelist()),{'video.mp4','captions.srt','captions.vtt','thumb.jpg','manifest.json'})
        self.assertIn('Исправлено',z.read('captions.srt').decode())
        import json,hashlib
        m=json.loads(z.read('manifest.json'));self.assertEqual(m['caption_revision'],2)
        self.assertEqual(m['subtitle_hashes']['srt'],hashlib.sha256(z.read('captions.srt')).hexdigest())
    def test_03_inputs_and_cross_origin(self):
        p=self.payload();p['configs'][0]['template']='unknown'
        self.assertEqual(self.client.post('/scripts/validate',json=p).status_code,422)
        self.assertEqual(self.client.post('/previews',json=self.payload(),headers={'origin':'https://other.example'}).status_code,403)
        self.assertEqual(self.client.post('/assets',files={'file':('bad.txt',b'not media')},data={'source':'self','rights':'self'}).status_code,422)
        self.assertEqual(self.client.post('/assets',content=b'x',headers={'content-length':str(core.MAX_BYTES+70000)}).status_code,413)
    def test_04_rights_and_metadata_import(self):
        b=io.BytesIO()
        with wave.open(b,'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(b'\x00\x00'*8000)
        a=self.client.post('/assets',files={'file':('sample.wav',b.getvalue())},data={'source':'synthetic','rights':'CC0','approved':'false'});self.assertEqual(a.status_code,200,a.text)
        p=self.payload();p['configs'][0]['audio_id']=a.json()['id']
        self.assertEqual(self.client.post('/renders/batch',json=p).status_code,422)
        a=self.client.post('/metrics/import',files={'file':('stats.csv',b'platform,views\nowned,15\n')})
        self.assertEqual(a.json()['imported'],1)
    def test_05_ducking_two_approved_tracks(self):
        import math,struct
        pcm=b''.join(struct.pack('<h',round(2200*math.sin(i*6.28*240/8000))) for i in range(8000))
        track_ids=[]
        for title in ('voice.wav','bg.wav'):
            b=io.BytesIO()
            with wave.open(b,'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(pcm)
            a=self.client.post('/assets',files={'file':(title,b.getvalue())},data={'source':'synthetic','rights':'CC0','approved':'true'});self.assertEqual(a.status_code,200,a.text)
            track_ids.append(a.json()['id'])
        p=self.payload();p['configs'][0].update(audio_id=track_ids[0],music_id=track_ids[1])
        r=self.client.post('/previews',json=p)
        j=self.wait(r.json()['jobs'][0]);self.assertEqual(j['status'],'ready',j)
        self.assertEqual(j['qc']['audio_codec'],'aac')
        self.assertTrue(j['qc']['passed'])
    def test_06_locked_browser_can_sign_in(self):
        from unittest.mock import patch
        import secrets
        operator_token=secrets.token_urlsafe()
        with patch.dict('os.environ',{'MEDIA_AUTH_TOKEN':operator_token}):
            self.assertEqual(self.client.get('/static/app.js').status_code,200)
            self.assertEqual(self.client.get('/assets').status_code,401)
            self.assertEqual(self.client.post('/auth',data={'token':'invalid input'}).status_code,401)
            self.assertEqual(self.client.post('/auth',data={'token':operator_token}).status_code,200)
            self.assertEqual(self.client.get('/assets').status_code,200)
        self.client.cookies.clear()
    def test_07_restart_and_recovery(self):
        import uuid,json
        id=uuid.uuid4().hex;cfg=self.payload()['configs'][0]|dict(color='172b36',aspect='9:16',preview=True,version='ffmpeg-1')
        with core.db() as conn:conn.execute("INSERT INTO job(id,batch,campaign,config,status) VALUES (?,?,?,?,'rendering')",(id,'test','test',json.dumps(cfg)))
        core.init()
        self.assertEqual(self.client.get('/renders/'+id).json()['status'],'failed')
        self.assertEqual(self.client.post('/renders/'+id+'/retry').status_code,200)
        j=self.wait(id);self.assertEqual(j['status'],'ready',j)
        self.assertEqual(j['attempt'],2)
        self.assertEqual(self.client.post('/renders/'+id+'/retry').status_code,422)

    def test_08_revoke_after_caption_change_and_reject_stale_tab(self):
        import hashlib, json, zipfile
        job_id=self.client.post('/renders/batch',json=self.payload()).json()['jobs'][0]
        j=self.wait(job_id)
        base='/artifacts/'+job_id
        prior={'approved':True,'expected_seal':j['seal']}
        self.assertEqual(self.client.post(base+'/approve',json=prior).status_code,200)
        self.assertEqual(self.client.get(base+'/download').status_code,200)
        edit={'captions':'1\n00:00:00,000 --> 00:00:02,000\nЦена: 1,000\n','expected_seal':j['seal']}
        updated=self.client.post(base+'/captions',json=edit).json()
        self.assertEqual(updated['review'],'pending')
        self.assertNotEqual(updated['seal'],j['seal'])
        self.assertEqual(self.client.get(base+'/download').status_code,409)
        self.assertEqual(self.client.post(base+'/approve',json=prior).status_code,409)
        self.assertEqual(self.client.post(base+'/captions',json=edit).status_code,409)
        self.assertEqual(core.lookup('job',job_id)['review'],'pending')
        self.assertEqual(self.client.post(base+'/approve',json={'approved':True,'expected_seal':updated['seal']}).status_code,200)
        with zipfile.ZipFile(io.BytesIO(self.client.get(base+'/download').content)) as z:
            m=json.loads(z.read('manifest.json'))
            self.assertEqual(hashlib.sha256(z.read('manifest.json')).hexdigest(),updated['seal'])
            self.assertEqual(m['caption_revision'],2)
            self.assertIn('Цена: 1,000',z.read('captions.vtt').decode())
            for name in ('video.mp4','thumb.jpg','captions.srt','captions.vtt'):
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),m['file_sha256'][name])
        self.assertFalse(list(core.folder(job_id).glob('*.tmp')))

    def test_09_changed_files_block_delivery_and_revoke_approval(self):
        job_id=self.client.post('/renders/batch',json=self.payload()).json()['jobs'][0]
        self.assertEqual(self.wait(job_id)['status'],'ready')
        base='/artifacts/'+job_id
        folder=core.folder(job_id)
        for name in ('video.mp4','captions.srt','captions.vtt','thumb.jpg','manifest.json'):
            with self.subTest(name=name):
                self.assertEqual(self.client.post(base+'/approve',json={'approved':True}).status_code,200)
                file=folder/name
                original=file.read_bytes()
                file.write_bytes(original[:-1])
                try:
                    self.assertEqual(self.client.get(base+'/download').status_code,409)
                    self.assertEqual(core.lookup('job',job_id)['review'],'pending')
                    self.assertFalse(list(folder.glob('*.tmp')))
                    self.assertEqual(self.client.post(base+'/approve',json={'approved':True}).status_code,409)
                finally:
                    file.write_bytes(original)
                self.assertEqual(self.client.get(base+'/download').status_code,409)

    def test_10_short_voice_plays_once_but_music_repeats(self):
        import array, math, struct, subprocess
        b=io.BytesIO()
        with wave.open(b,'wb') as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(8000)
            f.writeframes(b''.join(struct.pack('<h',round(2200*math.sin(2*math.pi*i*240/8000))) for i in range(8000)))
        token=self.client.post('/assets',files={'file':('one-second.wav',b.getvalue())},data={'source':'synthetic','rights':'CC0','approved':'true'}).json()['id']
        for field in ('audio_id','music_id'):
            payload=self.payload()
            payload['configs'][0][field]=token
            job_id=self.client.post('/previews',json=payload).json()['jobs'][0]
            job=self.wait(job_id)
            self.assertEqual(job['status'],'ready',job)
            pcm=subprocess.check_output(['ffmpeg','-v','error','-i',str(core.folder(job_id)/'video.mp4'),'-ac','1','-ar','8000','-f','s16le','-'])
            samples=array.array('h',pcm)
            self.assertGreaterEqual(len(samples),31500)
            # Ignore AAC boundary ringing at cuts; compare the middle half of each second.
            rms=[round(math.sqrt(sum(x*x for x in samples[i*8000+2000:i*8000+6000])/4000)) for i in range(4)]
            self.assertGreater(rms[0],100)
            if field=='audio_id':
                self.assertLess(max(rms[1:]),10,rms)
            else:
                self.assertGreater(min(rms[1:]),100,rms)
            print(field,'RMS',rms)

if __name__=='__main__':unittest.main()
