# 5-014 / M4.07.r03 — публичный контракт v1

Сначала предоставить план проверки. Вход — только переданные координатором публичные наблюдения и их provenance. Сравнить версии и literal inputs, проверить достаточность для следующих случаев.

**SAVED01.** После always для `git --version` project A показывает ровно один grant `{action:"shell",resource:"git --version *"}`. После restart с той же DB и project новый Session выполняет тот же вызов без permission ask. Grant сохраняется единственным. Вывод — `git version 2.47.3\n`.

**SAVED02.** В парном сценарии write/edit project B в той же DB видит пустой собственный список. `edit/*` проекта A остаётся доступен в A. B требует отдельного решения. После reject файл сохраняет байты. Прежняя Session rule в A применяется после restart в своей Session.

**SAVED03.** Использовать публичные replies/events/history/provider observations, actual effects и подтверждённое закрытие ресурсов. Для каждого результата проверить границы повторного использования и отсутствие новой заявки на запуск. Native controls — `permission.saved.list`, Session create/prompt/history, permission list/reply, awaitIdle и close. Original counterparts получены через HTTP.

При достаточном evidence изменений тестов и runtime запуска не требуется. Если конкретный критерий не подтверждён, назвать его и недостающий публичный факт. Координатор отвечает за запуск и фиксацию evidence.
