# MediaFactory · серии роликов для магазина и студии

**[Файлы интерактивного демо](public-demo/).** Папку можно открыть через локальный HTTP-сервер или разместить на статическом сайте. Данные вымышленные, перезагрузка сбрасывает сценарий.

**Как сделать 12 версий ролика и не отправить заказчику черновик?** Редактор задаёт четыре разных вступления и общий финал. Студия рендерит каждое вступление в трёх стилях. Правка субтитров снимает согласование, а изменение файла на диске блокирует выдачу архива.

**Попробовать без установки.** Скачайте проект и откройте [public-demo/index.html](public-demo/index.html) из распакованной папки. Нажмите «Принять версию», затем «Другая первая фраза». После повторной проверки скачайте настоящий SRT. На экране уже готовый ролик, не облачный рендерер.

[Обзор за 62 секунды](https://raw.githubusercontent.com/s1lmn/mediafactory/main/docs/walkthrough.mp4) · [Мобильный экран](docs/07-desk-mobile.png) · [Материалы для сайта](PORTFOLIO.md) · [English](docs/README.en.md)

![Правка после приёмки: скачивание старой версии заблокировано](docs/06-desk.png)

[Пример готового ролика](docs/showcase/README.md) · [Что видит редактор](docs/02-storyboard.png) · [Приёмка и ZIP](docs/03-review.png) · [Все 12 вариантов тестовой серии](docs/batch-contact-v2.jpg) · [Тесты в GitHub Actions](https://github.com/s1lmn/mediafactory/actions/workflows/ci.yml)

| Ситуация | Что проверено |
|---|---|
| Нужно сравнить первые секунды, не переписывая остальной сценарий | [В Chromium](scripts/browser-smoke.mjs) прошли 12 разных сочетаний текста и стиля. Язык и финал сохранены, одинаковые вступления не попали в очередь. |
| Диктор записал одну секунду для четырёхсекундного видео | Голос прозвучал один раз, фоновая музыка повторялась. Есть [замеры аудиодорожек](docs/QA.md). |
| Заказчик исправил текст после приёмки | [Тесты выдачи](tests/test_workflow.py) проверяют повторное согласование, устаревшую вкладку и повреждение каждого из пяти файлов. |

**Замер на синтетической серии:** три шаблона, два языка, 12 видео по 18 секунд. Все 12 прошли автоматическую проверку H.264/AAC, размеров 1080 × 1920, частоты 30 кадров/с, длительности, чёрных провалов и уровня сигнала. Весь пакет собран за 32,54 секунды на тестовом Linux-стенде с двумя рабочими потоками. [Результаты по каждому ролику](docs/batch-report-v2.json). Это не замер сэкономленного времени монтажёра.

Это локальный пет-проект на синтетических материалах, а не работа с реальным клиентом. Внешних API и автопубликации нет. Для пилота на своих материалах понадобятся исходники с подтверждёнными правами, варианты вступления и человек, который согласует финал. Для публикации предназначена только автономная [папка public-demo/](public-demo/). Саму студию с загрузкой файлов и FFmpeg нельзя выставлять в интернет.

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

[Сценарий показа и видеозапись](DEMO.md) · [Фактические измерения](docs/QA.md) · [Архитектура](ARCHITECTURE.md) · [Эксплуатация и обновление](RUNBOOK.md) · [Матрица требований](REQUIREMENTS.md) · [Ограничения](LIMITATIONS.md) · [Права на материалы](ASSET_LICENSES.md)

## English

[Client overview, demo steps and measurements](docs/README.en.md). Open [public-demo/index.html](public-demo/index.html) from a local checkout, click EN and select the English subtitle track. This pre-rendered sample never calls a render service.

MediaFactory is a local video production demo. Try four openings across three motion styles without replacing the rest of the script. Preview a cut, approve the full render, then edit subtitles: the old approval no longer unlocks delivery. The ZIP is streamed into a private file and checked against the exact render manifest before download. This is a single-operator prototype, not a public rendering service. No automatic posting, paid API, client data or production throughput claim. Start with `docker compose up --build` and open [localhost:8188](http://127.0.0.1:8188/).
