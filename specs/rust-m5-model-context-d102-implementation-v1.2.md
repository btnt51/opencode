# D102 v1.2 · M5.09.r.generate.text.error

Дельта к v1.1. Пути и команды сохранены.
D102-R1. Promise, доступный провайдер p с chat-моделью c и image-моделью i. Подтвердить наличие i через ctx.model.list({types:["image"]}). Модель m отсутствует.
D102-R2. Внутри плагина проверить отклонения ctx.generate.text({prompt:"hello",model:{providerID:"p",id}}). Для m ожидать _tag:"Generate.ModelNotFoundError", providerID:"p", modelID:"m", message:"Model not found: p/m". Для i ожидать _tag:"Generate.UnsupportedModelError", providerID:"p", modelID:"i", capability:"chat", message:"p/i is a image model, not a chat model".
D102-R3. После каждого отказа запросить c и проверить точный {text} локальной модели. Неверные ссылки не должны запускать генерацию. Закрыть экземпляр и проверить EOF.
Original 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/generate.ts:173–190. В epic-six доступны chat, image, video, decision через Model.available(types). Точное совпадение обоих ID. Сохранить артикль Original, типизированную причину D98 и HTTP-семантику ModelSelectionError. Не классифицировать ошибки по тексту.
