# OCN04-JOBS v1.1 · Дополнение к публичным проверкам OJ03

Остальные требования [брифа v1.0](rust-ocn-04-jobs-tester-v1.0.md) сохранены. Дополняй только свои native-client-jobs, запуски у координатора. В TUI on и coding с Basic использовать четыре Session, созданные публичным POST. ROOT, CHILD с parentID=ROOT, GRANDCHILD с parentID=CHILD и независимая OTHER.

Все GET /api/session?limit=200&order=desc возвращают 200 {data:[SessionInfo...],cursor:{...}}. С дополнительным параметром parentID=ROOT ожидать только CHILD, при CHILD только GRANDCHILD, при GRANDCHILD и ses_ocn_missing пустой массив, при строковом null только ROOT и OTHER, без фильтра все четыре. Проверять ID, parentID и отсутствие лишних элементов до и после штатного restart того же профиля. При limit=1&order=desc&parentID=ROOT результат по-прежнему CHILD. Общая сортировка, pagination и отдельная панель Shell в критерии не входят.
