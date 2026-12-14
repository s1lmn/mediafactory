# MediaFactory · серии роликов для магазина и студии

**Как сделать 12 версий ролика и не отправить заказчику черновик?** Редактор задаёт четыре разных вступления и общий финал. Студия рендерит каждое вступление в трёх стилях. Правка субтитров снимает согласование, а изменение файла на диске блокирует выдачу архива.

[Пример готового ролика](docs/showcase/README.md) · [Что видит редактор](docs/02-storyboard.png) · [Приёмка и ZIP](docs/03-review.png) · [Все 12 вариантов тестовой серии](docs/05-batch-contact-sheet.jpg) · [Тесты в GitHub Actions](https://github.com/s1lmn/mediafactory/actions/workflows/ci.yml) · [English](#english)

| Ситуация | Что проверено |
|---|---|
| Нужно сравнить первые секунды, не переписывая остальной сценарий | [В Chromium](scripts/browser-smoke.mjs) прошли 12 разных сочетаний текста и стиля. Язык и финал сохранены, одинаковые вступления не попали в очередь. |
| Диктор записал одну секунду для четырёхсекундного видео | Голос прозвучал один раз, фоновая музыка повторялась. Есть [замеры аудиодорожек](docs/QA.md). |
| Заказчик исправил текст после приёмки | [Тесты выдачи](tests/test_workflow.py) проверяют повторное согласование, устаревшую вкладку и повреждение каждого из пяти файлов. |

Это локальный пет-проект на синтетических материалах, а не работа с реальным клиентом. Внешних API и автопубликации нет. Для пилота на своих материалах понадобятся исходники с подтверждёнными правами, варианты вступления и человек, который согласует финал. Публиковать этот стенд в интернете нельзя.

## Запустить у себя

Нужны Git и Docker с Compose. При первой сборке требуется интернет.

```sh
git clone https://github.com/s1lmn/mediafactory.git
cd mediafactory
docker compose up --build
```

Откройте [127.0.0.1:8188](http://127.0.0.1:8188/). Остановка: `docker compose down`. Сохранённые ролики остаются в томе `output`.

1. Создайте кампанию с готовыми полями. Для первого прогона исходники не нужны.
2. Оставьте две сцены по две секунды, нажмите **Проверить**, затем **Сделать предпросмотр**. В очереди откройте результат. Черновик нельзя принять как готовый файл.
3. Нажмите **Собрать один ролик**. Откройте полный ролик, проверьте кадр и субтитры, нажмите **Принять**. Скачайте ZIP. Измените и сохраните SRT: пока не примете новую версию, выгрузка закрыта. Для изменения текста **в кадре** пересоберите сцены.
4. Для серии укажите ещё три вступления, каждое с новой строки. **Собрать 12 вариантов** использует три стиля и четыре вступления, включая исходную фразу. Без дополнительных вступлений создаются только три варианта.

![Экран монтажа: длительность, сцены и вступления](docs/02-storyboard.png)

### Альтернатива без Docker

Linux, Python 3.12, FFmpeg с libx264, AAC, drawtext, фильтрами аудио и ffprobe, шрифт DejaVu Sans Bold. Выполняйте в каталоге проекта.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn mediafactory.api:app --host 127.0.0.1 --port 8188
```

Для локальной озвучки на английском нужен Flite в FFmpeg. Для чернового распознавания на английском: `python -m pip install -r requirements-speech.txt`. Субтитры можно редактировать вручную без этих компонентов.

[Сценарий показа и запись первой версии](DEMO.md) · [Фактические измерения](docs/QA.md) · [Архитектура](ARCHITECTURE.md) · [Эксплуатация и обновление](RUNBOOK.md) · [Матрица требований](REQUIREMENTS.md) · [Ограничения](LIMITATIONS.md) · [Права на материалы](ASSET_LICENSES.md)

## English

MediaFactory is a local video production demo. Try four openings across three motion styles without replacing the rest of the script. Preview a cut, approve the full render, then edit subtitles: the old approval no longer unlocks delivery. The ZIP is streamed into a private file and checked against the exact render manifest before download. This is a single-operator prototype, not a public rendering service. No automatic posting, paid API, client data or production throughput claim. Start with `docker compose up --build` and open [localhost:8188](http://127.0.0.1:8188/).
