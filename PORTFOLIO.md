# MediaFactory · материалы для eloshkarev.ru

**RU / Серии роликов без путаницы с версиями**

Маркетологу нужны разные вступления одного ролика, а заказчику важно получить именно согласованную редакцию. Я собрал локальную студию: редактор задаёт сцены, FFmpeg собирает варианты, а перед выдачей ZIP система проверяет файлы по контрольным суммам. Даже исправление одной реплики снимает прежнее согласование. На учебном стенде автоматическую проверку прошли 12 из 12 вертикальных роликов по 18 секунд. Все исходники синтетические.

**EN / Batch video production with version-aware approval**

A marketing team needs several openings for the same film, while reviewers need confidence that the delivered version is the one they approved. I built a local editor that renders variations with FFmpeg and checks the actual files against a manifest before releasing the ZIP. Even a caption edit revokes the previous approval. All 12 synthetic eighteen-second videos passed automated checks in the local batch.

**Кнопка:** «Попробовать правку субтитров» / “Try editing subtitles”. Скопируйте только содержимое [public-demo/](public-demo/) в отдельную директорию сайта. Точка входа `index.html`. Нужны относительные JS, CSS, MP4 и JPG рядом. Полноэкранный запуск предпочтительнее узкого встроенного окна. В демо можно получить SRT на русском или английском. Загрузка исходников и рендер не предусмотрены.

**Обложка:** [экран проверки](docs/06-desk.png) · [телефон](docs/07-desk-mobile.png). Alt: «Субтитры ролика о настольном свете после правки и до повторной приёмки» / “Desk light subtitles after editing, before the next approval”.

**Дополнительно:** [сцены и варианты](docs/02-storyboard.png) · [выдача ZIP](docs/03-review.png) · [серия по кадрам](docs/batch-contact-v2.jpg) · [обзор 62 с](docs/walkthrough.mp4) · [ролик с музыкой, 12 с](public-demo/lamp.mp4) · [код](https://github.com/s1lmn/mediafactory) · [методика](docs/QA.md).

**Стек:** Python · FastAPI · SQLite · FFmpeg / ffprobe · Pillow · Playwright. Показатели стенда не означают экономию времени, гарантированные охваты или внедрение у клиента.
