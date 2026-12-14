# MediaFactory

Локальная студия пакетного видеопроизводства: бриф, ассеты с отметкой о правах, сценарий, очередь FFmpeg, контроль качества и ручное согласование выгрузки. Без платных API и без автопубликации. Демобренд Northline вымышлен.

![Интерфейс MediaFactory](docs/03-review.png)

## Запуск

```sh
docker compose up --build
```

Откройте [127.0.0.1:8000](http://127.0.0.1:8000/). Альтернатива: Python 3.12, FFmpeg/ffprobe (libx264, drawtext, flite и AAC), DejaVu Sans.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn mediafactory.api:app --host 127.0.0.1 --port 8000
```

1. Создайте кампанию и нажмите «Проверить» под сценарием.
2. Сделайте предпросмотр, откройте готовую задачу и посмотрите результат с субтитрами.
3. Соберите 12 вариантов. После проверки нужного файла нажмите «Принять» и скачайте ZIP с MP4, SRT/VTT, кадром и манифестом.

[Воспроизводимый тест серии](DEMO.md) · [Фактическая приёмка](docs/QA.md) · [Матрица требований](REQUIREMENTS.md) · [Ограничения](LIMITATIONS.md)

## English

MediaFactory is a local video operations demo. Create a campaign, register cleared assets, edit a storyboard, render previews or full batches, inspect QC, and approve each export. Uses a two-worker FFmpeg queue and a SQLite job ledger. The default demo makes no external API calls and publishes nothing.

Англоязычная дорожка: кнопка локальной озвучки использует Flite в FFmpeg. Для локального распознавания установите `python -m pip install -r requirements-speech.txt`. Результат — черновик, его нужно проверить. Ручные субтитры доступны и без speech-профиля.
