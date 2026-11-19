# Состояние исходных фикстур · реализация v1.0

IS01–IS06, M0.49.r03, стори 1-036. Базовые 117 мастеров r01
приняты на попытке 27 и остаются закрыты для записи.

- IS01: 117 строк с точным хешем и 101/16 исходных N. Для
  каждой применимость instructions, plugin, claims и jobs.
- IS02: наполнить шесть форм schema в 55 случаях: blob26,
  state26, entry34, checkpoint8, context_epoch21, context_entry5.
  Legacy session_entry не учитывается как инструкция.
- IS03: KV25, writer-compatible современный plugin/job storage20,
  5 исторических KV без соответствующего writer. Проверить
  UTF-16 namespace, JSON и ссылку job marker на сообщение.
- IS04: 29 записей time_suspended, из них 20 current/bridge
  execution claims, 8 historical suspension и 1 next-import.
  Resume field у 14 current/bridge записей.
- IS05: точные рецепты, integrity/FK/readback значений и хешей
  на отдельных SQLite копиях. Сохранить доказанные очистки и rename.
- IS06: независимая проверка всех данных, review и canonical.
  Нативный restart активных claim/job входит в другие задачи.

Координатор ведёт новые specs/evidence, отдельный тестер владеет
rust/e2e/tests/fixture-state. Исходники и мастера не меняются.
