# 4-038 / M3.19.r02, публичное задание, v1.1

Сначала вернуть план. PR-R01–06 покрывают только согласованные event-backed inbox rows и User projections. Authoritative facts, родная история/seq и legacy baseline, execution и claims сохраняются. Полная потеря native history исключена. Публичные поверхности: serve --db, V2 prompt/inbox update/cancel, inbox/message reads, resume и interrupt. Координатор до запуска даёт exact offline loss protocol и receipts неизменности authoritative inputs.

1. Принять и отменить B, затем старое поколение D.
2. Принять C и отдельно доставить через explicit resume с безопасным controlled provider, дождаться idle. Повторить для readmitted D с новым text/metadata. Затем admit-only A как queue. Сохранить существующие assistant messages как authoritative baseline.
3. Сохранить snapshots, штатно закрыть профиль, применить согласованный оператор, открыть обычным способом. A pending, B отсутствует, C/D видимы по одному разу, поколения payload/metadata, время, identity и порядок совпадают с первым снимком. User имеет text, а не content[]. Native seq placement допускается восстановить по сохранённой history. Бизнес-данные устойчивого Delivered точно {sessionID,inboxID}. Повторное открытие не добавляет фактов, модель не вызывается, pending A не исполняется.
4. Legacy/mixed: ранее доставленный old input с enqueue без Delivered не становится pending. Старые поколения не подменяют новое D. Input после inbox.update без durable update остаётся baseline; его реальное актуальное состояние не входит в удаляемый набор.
5. Если оператор отдельно повреждает обязательный prefix поколения, объявленного recoverable, ожидается явная ошибка до исполнения этой области. Не считать пустую проекцию успехом.

Только публичные operator protocol и sanitized receipts; без SQL/production inspection. Запись rust/e2e/tests/m3-session-projection/, разрешённые public helpers и .opencode/skills/unit-tests/SKILL.md до edits. Из rust/ использовать python3 -m unittest discover -s e2e/tests/m3-session-projection -p 'test_*.py' -v. Временные профили и bounded cleanup.

Положительная и повреждённая копии создаются только после закрытия процессов исходного owned profile. Манифест потерь и authoritative receipts сохраняются отдельно. Отрицательный case ожидает ненулевой startup exit со штатным STORAGE_FAILED до readiness и без вызовов провайдера. Сравнивать неизменность authoritative данных, не всего файла SQLite после законного возврата производных строк.
