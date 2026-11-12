# M0.22 — uninstall reference

**M0.22 принят; итоговое ревью CLEAR.** UNINSTALL01–06,
briefs v1.0.3, oraclev1.0.2;8 вызовов compiled Original A9.8.7 на отдельных
установках. Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Production не менялся; это curl/Linux reference, не Rust parity/full CLI.

- dry-run, non-TTY refusal и PTY Enter/default-No сохраняют файлы и service identity.
- force+keep-data+keep-config останавливает сервис, сохраняет data/config,
  удаляет cache/state. Полный публичный экспорт той же Session после restart равен.
- force и повторный force удаляют appdirs. Curl сохраняет бинарник и печатает
  ручной rm; эта команда НЕ исполнялась.
- Genuine sibling B9.8.8 сохраняет общий PATH в .bashrc. Оба binary hashes неизменны.
- Readonly locked-directory даёт настоящий Data PermissionDenied/exit1;
  locked sentinel сохранён, последующая очистка остальных appdirs/PATH выполнена.

Независимый тест1/1 за52.620s,8 фактических uninstall calls, naturalexits
[0,1,0,0,0,0,0,1], stderr всехпуст. Полный stdout сверяется сpublicoracle:
только узкий raw-spinner regex, ANSI CSI и точный owned-profile-root placeholder.
TTY80×24/CR/EOF, lifecycle, binary type/mode/hash и unrelated sentinel проверены.
Root отдельно подтвердил остановку обоих PID/listener в пределах10s,
helpercleanuptrue, rootabsent, все наблюдавшиеся owned процессы nonrunning.
Canonical Bun35/35 (cached); original A/B hashes после проверки совпадают.

Первая capability-попытка имела TTYtimeout из-за нулевого размера PTY; сохранена
непринятой. Исправленный capture8calls не заменял независимый тест. Его R1
ошибочно требовал отсутствующее поле fallback_used shared-helper; оба brief
уточнены без изменения cases/production. Финальный R2 прошёл.

Четыре исходных option-residual ID/variants сохраняются под M0.29; другие
installation methods/platforms не квалифицированы этим профилем и остаются
обязательствами M0.30/M0.36, Rust parity — M6.12. Whole-command acceptance не заявлена.

[Qualification](rust-m0r1-uninstall-qualification.json),
[public oracles](rust-m0r1-uninstall-public-oracles.json),
[manifest](evidence/rust-m0r1-uninstall/manifest.json),
[public archive](evidence/rust-m0r1-uninstall/public-observations.tar.gz).
Полные исходные streams/config/sentinel/HTTP/diagnostics PRIVATE/hash-bound;
архив содержит отдельные recursive projections и воспроизводимые operators/tests.
Локальный finalrun:rust/target/qualification/m0r1-uninstall-v103-r2.

Матрица:808accepted/161missing; все969IDs/operations/variants сохранены.
Следующий ID — M0.23; полный M0 остаётся открытым.
