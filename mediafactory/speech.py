"""Optional local English demo speech. Does not emulate a particular person."""
import re
import tempfile
from pathlib import Path
from . import core as c, quality

def synthesize(text):
    if not re.fullmatch(r"[A-Za-z0-9 ,'!.?()\-]{1,220}",text):raise ValueError('The local voice accepts 1–220 English characters')
    with tempfile.TemporaryDirectory(prefix='speech-') as folder:
        textfile=Path(folder)/'voice.txt';textfile.write_text(text,encoding='utf-8')
        wave=Path(folder)/'voice.wav'
        c.run(['ffmpeg','-v','error','-f','lavfi','-i',f'flite=textfile={textfile}:voice=kal','-ar','16000','-ac','1','-t','25','-y',str(wave)],15)
        return c.register(wave,'Local English voice.wav','Synthesized locally by Flite stock voice','Stock Flite / generated narration; verify usage for your deployment',True)

def transcript(asset):
    from pocketsphinx import Decoder
    if not asset['approved'] or asset['kind']!='audio':raise ValueError('An approved audio asset is required')
    with tempfile.TemporaryDirectory(prefix='transcribe-') as folder:
        pcm=Path(folder)/'speech.pcm'
        source=quality.snapshot(c.ROOT,Path(folder),asset,c.MAX_BYTES)
        c.run(['ffmpeg','-v','error',*quality.INPUT_LIMITS,'-i',str(source),'-t','30','-ar','16000','-ac','1','-f','s16le','-y',str(pcm)],15)
        d=Decoder(samprate=16000,loglevel='ERROR')
        d.start_utt();d.process_raw(pcm.read_bytes(),False,True);d.end_utt()
        result=d.hyp()
        words=[]
        for w in d.seg():
            if re.fullmatch(r"[a-z][a-z'\-]*(?:\(\d+\))?",w.word):
                words.append({'word':w.word,'start':round(w.start_frame/100,2),'end':round((w.end_frame+1)/100,2)})
        return {'profile':'PocketSphinx English local','text':result.hypstr if result else '', 'words':words,'review_required':True}
