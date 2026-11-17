# Public operation supplement v3

ADC01–06,16cases/9requests неизменны. После reserve3 сначала corrections, gates
только по команде coordinator. Previousv1/v2/isolation/evidence/cleanup сохраняются.

## Import-only links

Own node_modules/effect должен быть symlink package, не directory с вложенной ссылкой.
Metadata repair разрешён только для собственного entry:

```python
from pathlib import Path
import shutil
import stat
owned = Path('/home/btnt51/ai/opencode/rust/e2e/tests/vertex-adc-resolution/node_modules/effect')
target = Path('/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai/node_modules/effect')
assert target.is_dir()
if owned.is_symlink():
    owned.unlink()
if owned.exists():
    assert owned.is_dir()
    shutil.rmtree(owned)
owned.parent.mkdir(parents=True, exist_ok=True)
owned.symlink_to(target, target_is_directory=True)
assert stat.S_ISLNK(owned.lstat().st_mode)
assert owned.resolve(strict=True) == target.resolve(strict=True)
```

Target/store не менять/удалять. Аналогично подтвердить ранее разрешённые own ai/bun
links. Никаких installs/source reads: разрешены только link metadata.

## Port и query

После serve, до stop: `const port = server.port`, guard typeof port number;
отсутствие — setup failure. Последующий TCP connect использует сохранённый port,
не server.port послеstop. Нужен настоящий ECONNREFUSED иstop/refusal timestamps.

Metadata request query проверяется как decoded значение:
```ts
const url = new URL(request.url)
const validQuery = [...url.searchParams.keys()].length === 1 &&
  url.searchParams.get('scopes') === 'https://www.googleapis.com/auth/cloud-platform'
```
Отдельно exactGET/tokenpathname/Metadata-Flavor:Google. Корректное percentencoding
допустимо, лишние/duplicatekeys — failure. Это тот же oracle, не новая ожидаемаяоперация.

Correctionscomplete до gates; firstfailedgate STOP/no retry/preserveevidence.
