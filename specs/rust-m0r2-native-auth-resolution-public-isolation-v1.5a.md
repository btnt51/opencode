# Public operation clarification v1.5a — DR05/DR06

Coordinator создаёт изоляцию; launcher проверяет её до native imports и не вызывает unshare.
До namespaces coordinator читает readlink `/proc/self/ns/{user,mnt,pid,net}` и передаёт:
`DR_HOST_NS_USER`, `DR_HOST_NS_MNT`, `DR_HOST_NS_PID`, `DR_HOST_NS_NET`.
Это несекретные строки вида `net:[4026531992]`.

Launcher сохраняет исходные и текущие readlink, требует различия каждой из четырёх
пар. Missing/malformed/equal — failed setup gate. Proc отражает новый PID namespace.
Boolean isolated flag недостаточен.

Проверить actual данные `ip -j link show`, `ip -j address show`,
`ip -j route show table all`, `ip -j -6 route show table all`:
- только lo, включённый для работы;
- адреса IPv4 127.0.0.0/8 либо IPv6 ::1/128;
- все маршруты lo, назначения в этих диапазонах; broadcast loopback разрешён;
- default route запрещён.

Недоступная команда, parse failure или нарушение — failed setup без fallback/target.
Сохранить namespace/network proof и verdict. Native target не обязан получать DR_HOST_NS.

До единственного readiness tester исправляет оба своих файла по всему public
operation: hash-bound passing parse reuse, deadlines и cleanup. Syntax PASS
не освобождает от DR05/06; сохранять launcher неизменным не требуется.
