"""Three individually authored FFmpeg edits, for an apples-to-apples render baseline.
Preparation time of a human operator was not timed.
"""
from pathlib import Path
import json, os, tempfile, time, subprocess, resource
from mediafactory import core as c
src=Path(os.environ["MEDIA_BASELINE_SOURCE"])
dest=Path(os.environ["MEDIA_BASELINE_OUT"]);dest.mkdir(exist_ok=True)
cases=[
 ("showcase", [(0,6,"Точный рез без спешки"),(6,12,"Выберите нужный режим"),(12,18,"Сравните модели Northline")]),
 ("explainer", [(0,6,"Мастерская без лишнего"),(6,12,"Крепление остаётся на месте"),(12,18,"Откройте спецификацию")]),
 ("kinetic", [(0,6,"Три уровня освещения"),(6,12,"Свет остаётся мягким"),(12,18,"Сравните варианты")])]
rows=[]
with tempfile.TemporaryDirectory() as td:
 for name,cues in cases:
    t=time.monotonic(); prepared=[]
    for i,(start,end,caption) in enumerate(cues):
        text=Path(td)/f'caption-{i}.txt'
        from textwrap import fill
        text.write_text(fill(caption,20),encoding='utf8')
        fx=f"drawtext=fontfile={c.FONT}:textfile={text}:expansion=none:fontsize=55:fontcolor=white:x=(w-tw)/2:y=h*.64:box=1:boxcolor=black@0.75:boxborderw=12:enable='between(t,{start},{end-0.002})'"
        prepared.append(fx)
    build_s=time.monotonic()-t
    out=dest/(name+'-manual.mp4'); start=time.monotonic()
    c.run(['ffmpeg','-v','error','-filter_threads','1','-stream_loop','-1','-i',str(src),'-f','lavfi','-i','sine=frequency=198:sample_rate=48000','-t','18','-vf','scale=1080:1920,fps=30,format=yuv420p,'+','.join(prepared),'-af','volume=0.035','-c:v','libx264','-threads','2','-preset','ultrafast','-crf','23','-c:a','aac','-movflags','+faststart','-y',str(out)],55)
    measure=time.monotonic()-start; meta=c.probe(out); v=meta['streams'][0]
    assert (v['width'],v['height'],v['avg_frame_rate'],v['codec_name'])==(1080,1920,'30/1','h264')
    assert abs(float(meta['format']['duration'])-18)<.2
    rows.append(dict(profile=name,script_setup_seconds=round(build_s,4),render_seconds=round(measure,3),bytes=out.stat().st_size,duration=float(meta['format']['duration'])))
rec=dict(summary='Direct, individually authored timeline baseline; no measured human editing time, not an economy claim.',peak_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,items=rows)
(dest/'baseline-report.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2))
print(json.dumps(rec,ensure_ascii=False))
