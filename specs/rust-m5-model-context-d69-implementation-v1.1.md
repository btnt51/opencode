# E6-D7 D69 v1.1 · M5.09.r.editor.model.list.transform-order

ctx.model.transform(callback) принимает синхронный callback. Методы редактора синхронны и используются только внутри callback. Сохранить исходный каталог. После стабилизации проверять полные ctx.model.list() и ctx.model.list({types:["image"]}) до RPC. Promise возвращает Promise<Registration>, снятие await registration.dispose(). Ответы {location:{directory:ctx.location.directory},data} без undefined.

D69-R1. editor.list(providerID?:string): readonly Types.DeepMutable<Model.Info>[]. Доступные X=zz-x, W=aa-w добавлены в этом порядке, у X [z,i,d] с image i и disabled d, у W [a], недоступный Y исключён. Без аргумента порядок [z,i,d,a], фильтры X/W дают свои записи, Y и неизвестный ID дают []. Свежие массивы, общие объекты с get и повторным list внутри применения. Изменить имя z через элемент. После удаления i ранний массив сохраняет состав, новый исключает i. После снятия удаляющего callback i возвращается. Проверить полные значения и неизменность входных моделей.

D69-R2. A меняет z на A, B на B и удаляет i, C проверяет результат целевым методом. Явный reload даёт undefined и ABC. Два чтения видят B без повторов. Снятие B даёт ровно AC и A, повтор без изменений. Следующий reload AC, снятие C даёт A, снятие A возвращает z, снятие провайдера восстанавливает baseline.

D69-R3. Нет ранних маркеров. Каждый владелец закрывается один раз к завершению instance.dispose, EOF и exit 0. У чтения нет самостоятельного финализатора.

Зависимость M5.09.r000. Manifest 6-011 /tasks/69. Применимы state-replay-and-observer-failure, replacement-failure-persistence. К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/plugin/src/{promise,effect}/{model,registration}.ts, promise/adapter.ts:285–300,380–383, packages/core/src/{plugin/host.ts:237–258,model.ts:102–175,188–226,265–286,provider.ts:473–494,state.ts:191–270,plugin.ts:64–95,201–249}. Н — rust-m0r2-plugin-success/editor-catalog-v232/runtime65/result.json и domain-v232/runtime36/result.json, общие механизмы rust-m5/6-012.agent.transform.scope/original-02/result.json, M0r3 replacement-instructions-v232 и failure-persistence-v232. Runtime65 непосредственно покрывает чтение, изменение и снятие в двух SDK на более раннем baseline ec718a9f. Новые комбинации считать контрактом по исходникам.
В epic-six при подтверждённом расхождении разрешены только затронутые packages/core/src/{model,state,plugin,plugin/host}.ts, packages/plugin/src/promise/adapter.ts, rust/bridge-host/{main,sdk}.ts. Сохранить Original, клиент, внешние плагины и тесты. Проверки у координатора.

D69-R3. Очистка владельца завершается до успешного ответа instance.dispose. Основание M1C-02, rust/bridge-host/main.ts:521–528. Изменения продукта допустимы только при подтверждённом расхождении.
