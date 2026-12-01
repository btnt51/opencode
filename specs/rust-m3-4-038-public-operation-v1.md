# 4-038 — работа с закрытой тестовой копией

Оператор, предоставляемый координатором, вызывается как python3 "$OPENCODE_M3_PROJECTION_OPERATOR" OP DB MANIFEST. DB — абсолютный путь к закрытой БД внутри временного каталога теста. MANIFEST — абсолютный путь к JSON в том же временном каталоге:

```json
{"session":"ses_example","pending":"item_A","cancelled":"item_B","delivered":["item_C","item_D"],"updated":"item_U","legacy":"item_legacy"}
```

updated и legacy необязательны, если соответствующие случаи находятся в другом профиле. Действия:

- snapshot — печатает JSON с authoritative_sha256 (факты, native history, существующие ownership/rollout данные), событиями events в публичном wire-формате и состоянием указанных производных строк. У событий сохраняются Session, ID, created, seq и data.
- loss — работать только с отдельной закрытой копией из временного каталога. Удаляет объявленные производные строки A/B/C/D при сохранении authoritative данных. Печатает JSON с количеством физически удалённых строк в rows_removed и user_projections_removed, такими же authoritative_sha256 до и после в before и after. Копии sidecar принадлежат тому же профилю.
- corrupt — работать только с отдельной закрытой копией, намеренно удаляет обязательный enqueue факт pending A и оставляет метку recoverable. Печатает {corrupted:1}. Негативный запуск ожидает штатную ошибку хранения до ready.

Скопировать закрытый каталог средствами shutil.copytree и выбрать DB внутри копии. Старый профиль для mixed-case создаётся реальным предшествующим бинарником/host из OPENCODE_M3_PROJECTION_OLD_BIN и OPENCODE_M3_PROJECTION_OLD_HOST. Не записывать SQL/факты вручную в тесте. Повторный запуск read-only snapshot позволяет сопоставить authoritative receipts по обе стороны штатного recovery.

В snapshot поле baseline_modes сопоставляет ID указанного input и classification текущего поколения (recoverable, baseline либо null для исторического поколения). Для mixed U до и после loss требовать baseline.
