# Трассировка требований
| ID | Реализация | Где проверить |
|---|---|---|
| MF-01 | Кампания: аудитория, CTA, цвет, формат, язык, длительность, шрифт | /campaigns, UI; логотип накладывается в кадр |
| MF-02 | Проверка, FFprobe, SHA256, лицензия, ограничение размера и превью | /assets, test_03/04 |
| MF-03 | Редактор сцен, JSON в API, валидация и snapshot | /scripts/validate, browser smoke |
| MF-04 | Showcase, Explainer, Kinetic | Отчёт серии, docs/05, sample outputs |
| MF-05 | Озвучка и фон с ducking, нормализация, SRT/VTT, локальная озвучка/STT при установленном профиле | tests плюс docs/QA и ограничения |
| MF-06 | Уменьшенный render с теми же сценами и длительностью | test_01 и видео в браузере |
| MF-07 | Batch до 12, очередь, отмена, повтор только failed | tests, browser-smoke.mjs, batch-report, очередь |
| MF-08 | FFprobe и blackdetect/volumedetect, визуальный просмотр | test_02, QA, контактный лист |
| MF-09 | Approve/reject, MP4/SRT/VTT/thumbnail/manifest ZIP | test_02, test_08–09, handoff.py |
| MF-10 | Время, стоимость API (0 у локального профиля), результат, байты, CSV | /metrics, test_04 |

Проверки 15.12: MF-02/06/08/09 — [контроль входов, область титров, смена статуса, привязка файлов](tests/test_quality.py); MF-07 — управляемая отмена до кодирования и повтор после восстановления исходника. [Демо без рендера](public-demo/) проверяется [отдельным сценарием](scripts/demo-smoke.mjs). [Ограничения испытаний](docs/QA.md).
