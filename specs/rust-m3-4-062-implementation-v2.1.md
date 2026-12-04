# 4-062 v2.1. CC-R04 public observation

Дополнение к v2; применяется к текущему циклу. Native SSE — live stream, события при запуске могут быть отправлены до подключения клиента. Provider удерживает настоящий request3 до успешного session.history с lastExecution.steps=1, physicalAttempts=3, status=running. Дождаться connected на подписке, разрешить завершение provider и проверить terminal events/history, затем инертный reopen без request4. Задать явный --recovery-max-attempts 1. Единственное допущенное восстановление и реальный provider exchange при лимите 1 косвенно подтверждают recovery ordinal 1. Не заявлять, что пропущенное startup событие наблюдалось. До исходного prompt также подтвердить connected на обоих нужных потоках событий. Все остальные условия CC-R01–04 и selector прежние.

Не вводить новый runtime barrier или диагностическую API только ради наблюдения startup.
