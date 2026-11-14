# Alibaba: Core overlays и Settings

Пять [декларативных карточек](evidence/rust-m0r2-alibaba-core-settings/contract1.json)
описывают одну границу M0.32.r01.provider-alibaba.core-overlay-settings:

| Карточка | Что установлено по исходникам |
| --- | --- |
| ACS-OVERLAY | Рекурсивное объединение объектов; замена массивов и скаляров, сохранение null/false/пустой строки |
| ACS-DOCUMENTS | Объединение явно заданной последовательности document-записей по точному provider ID |
| ACS-PACKAGES | Три legacy package → Alibaba API subpath; нормализация старого scope без переименования registry ID |
| ACS-FILTER | Полные наборы ключей, потребляемых Core; конкретная проекция Settings без timeout |
| ACS-SETTINGS | Три top-level AI factory: provider options, HTTP defaults, headers и отдельные API descriptors |

Точные входы, ожидаемые проекции и ссылки находятся в карточках. Baseline закреплён:
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. README описывает API и региональную маршрутизацию;
для Core merge/filter/Settings использованы закреплённые определения и существующие
ожидания тестов. Тесты не запускались. [Проверки](evidence/rust-m0r2-alibaba-core-settings/checks1.json)
проверяют идентичность источников и якоря; семантический вывод проверяется ревью.

Это К, не наблюдённое исполнение. Порядок переданных записей не доказывает порядок
обнаружения конфигурации. Экспортированный fold helper не означает автоматический
вызов для Alibaba. Общая Core-граница provider/model → native Settings и адаптация
прямых AI factory рассматриваются отдельно, без заявления о полном runtime пути.

Header/body здесь — объявленные defaults, не отправленный запрос. Marker показывает
перенос поля в descriptor, не поддержку wire option. Credentials, template application,
окружение, каталог/доступность моделей и фактическое изменение конфигурации не проверялись.

Переиспользуются восемь принятых [direct AI outcomes](rust-m0r2-alibaba-placement-api-status.md).
Остаются discovery ordering, credential/config-template пути, model/variant selection
и ошибки, остальные placement cases и providers. Этот результат не закрывает r01/M0.32.
[Итоговый акт](rust-m0r2-alibaba-core-settings-qualification.json). M0 — 30/65;
193 родителя — 43/58/92; матрица — 968/1/969.
