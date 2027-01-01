# E6-D12 D112 v1.0 · M5.10.r.experimental.generate.image.finalizer

Дельта к specs/rust-m5-model-context-d111-implementation-v1.0.md. Сохранить общий контракт, изоляцию M4, проверку RPC, журнала, EOF, exit 0 и маркера владельца. Сценарий заменить следующим.

D112-R1/R2/R3. Повторить D111 отдельно для исходной ошибки Effect.fail и прерывания дочернего fiber после подтверждённой успешной генерации mapped, когда fiber ожидает. Проверить соответственно единственную заданную ошибку и только прерывание. В обоих случаях однократное закрытие области, восстановление m, двойной dispose, успешный повтор, однократное закрытие владельца.

К по 0cb1d0f04eade50562487292f53f5146cb07734d, дополнительно packages/{schema/src/{prompt,schema},ai/src/{provider-error,route/executor,protocols/utils/media-input}}.ts. Источники D109, 6-012 /tasks/146, зависимость M5.10.r000. Пути production D109, дополнительно только при доказанной необходимости packages/ai/src/{route/executor,provider-error,schema/errors}.ts. Не менять клиент, Protocol, тесты. Проверки отдельно по ID у координатора.
