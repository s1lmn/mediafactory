# Архитектура
```mermaid
flowchart LR
  UI[Browser: campaign, assets, editor, QC] --> API[FastAPI + OpenAPI]
  API --> DB[(SQLite WAL: campaign, asset, job)]
  API --> FS[(Local immutable input keys)]
  DB --> Q[Bounded two-worker queue]
  Q --> FF[FFmpeg / ffprobe]
  FF --> FS
  FS --> API
```
**ADR-1.** Запуск без Redis и PostgreSQL для автономного демо. SQLite хранит состояние; один процесс сервера и два worker thread. При рестарте активная задача помечается failed, повтор запускает только её. Не предназначено для нескольких процессов uvicorn и распределённых workers.

**ADR-2.** Кодек, фильтры, аргументы и выходные пути определяет сервер. Текст попадает в drawtext через UTF-8-файл с отключённым expansion. Метаданные и версии фиксируются в manifest. Редактура субтитров сбрасывает предыдущее подтверждение.

**ADR-3.** Low-res preview рендерится тем же pipeline. Preview можно смотреть, нельзя выдавать как согласованный полный экспорт. Платные предложения не реализованы в фоне.
