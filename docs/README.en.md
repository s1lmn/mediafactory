# MediaFactory · Product video production and approval

A marketing team wants to compare several openings without losing track of which cut and captions were approved. This local studio renders a batch from one storyboard, checks each file and prevents delivery of a changed version under the original approval.

[Russian overview](../README.md) · [Watch the 62-second walkthrough](https://raw.githubusercontent.com/s1lmn/mediafactory/main/docs/walkthrough.mp4) · [Sample film](../public-demo/lamp.mp4) · [Test evidence](QA.md) · [GitHub Actions](https://github.com/s1lmn/mediafactory/actions/workflows/ci.yml)

## Try the offline editor

Download the repository, open [public-demo/index.html](../public-demo/index.html), select EN in the header and choose the EN subtitle track. These are separate settings. Play the clip, jump to the second scene, then approve the current captions. Try another opening: export closes. Review and approve the edit to download an actual SRT file. Each language has its own approval. Reset clears both tracks in this tab.

![A caption change blocks delivery until the updated version is approved](06-desk.png)

The 12-second video is pre-rendered. It was made from original artwork and a synthetic soundtrack. The offline exercise exports captions only, not a new video, and does not upload content. Only the five files in `public-demo/` are intended for static hosting.

## What was measured

- [Twelve 18-second videos](batch-report-v2.json) across three motion templates and two languages: H.264/AAC, 1080 × 1920, 30 fps. All passed automated checks for codecs, frame rate, duration, audio peak and black intervals. [Contact sheet](batch-contact-v2.jpg).
- Local batch time: 32.54 seconds for twelve files with two workers on a shared Linux environment. This is not a measurement of hours saved or a production throughput promise.
- In separate browser checks, twelve distinct four-second variants were created from four openings. The local studio also rendered a preview, rejected stale approvals and downloaded the new ZIP only after reapproval.
- A substituted input stopped the job before encoding. Restoring the registered bytes allowed a retry of the affected job. A silent voice track now produces a clear error rather than an AAC failure.

## Run the studio locally

```sh
git clone https://github.com/s1lmn/mediafactory.git
cd mediafactory
docker compose up --build
```

Open [localhost:8188](http://127.0.0.1:8188/) on the same machine. The local editor is in Russian. Select **Создать кампанию** (create campaign), **Проверить** (validate), **Сделать предпросмотр** (preview) and **Собрать один ролик** (render one). In the queue, select **Посмотреть** (review), then **Принять** (approve) to access the ZIP. Stop with `docker compose down`; keep the output volume to retain state.

Alternatively, on Linux with Python 3.12, DejaVu Sans Bold, FFmpeg and ffprobe:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -v
python -m uvicorn mediafactory.api:app --host 127.0.0.1 --port 8188
```

The [studio workflow](../scripts/browser-smoke.mjs) and [offline checks](../scripts/demo-smoke.mjs) use Playwright. [Architecture](../ARCHITECTURE.md) · [Limits](../LIMITATIONS.md) · [Security](../SECURITY.md) · [Assets](../ASSET_LICENSES.md).

FastAPI, SQLite WAL, two render workers, FFmpeg, Pillow and SHA-256 manifests. The studio is for a trusted local operator, not public uploads. English Flite and PocketSphinx are optional and transcription needs review. No paid APIs, automatic publishing or client footage.
