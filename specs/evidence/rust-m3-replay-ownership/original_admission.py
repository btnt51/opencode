"""Combine the pinned public Core Session and Bus services in their established isolated test layer."""
from pathlib import Path
import subprocess
import sys
import tempfile

package = Path(sys.argv[1]).resolve(strict=True)
source = package / "test/session-create.test.ts"
setup = source.read_text().split("// Durable Object SQLite,", 1)
assert len(setup) == 2, "pinned isolated Session test setup changed"
case = """
import { EventSequenceTable } from "@opencode/core/event/sql"
it.effect("admits a local user input while a replay owner remains assigned", () =>
  Effect.gen(function* () {
    const session = yield* Session.Service
    const bus = yield* Bus.Service
    const db = (yield* Database.Service).db
    const location = Location.Ref.make({ directory: AbsolutePath.make("/project") })
    const created = yield* session.create({ id: Session.ID.make("ses_local_with_replay_owner"), location })
    yield* bus.claim(created.id, "fixture-owner-a")
    const admitted = yield* session.prompt({ sessionID: created.id, text: "local admission after claim", resume: false })
    expect(yield* SessionInbox.find(db, admitted.id)).toMatchObject({
      id: admitted.id, sessionID: created.id, type: "user", payload: { text: "local admission after claim" },
    })
    expect(yield* db.select({ owner: EventSequenceTable.owner_id }).from(EventSequenceTable)
      .where(eq(EventSequenceTable.aggregate_id,created.id)).get().pipe(Effect.orDie)).toEqual({ owner: "fixture-owner-a" })
  }),
)
"""
with tempfile.NamedTemporaryFile(mode="w",dir=package/"test",prefix="m3-owner-fixture-",suffix=".test.ts") as test:
    test.write(setup[0] + case);test.flush()
    subprocess.run(["bun","run","test",str(Path(test.name).relative_to(package))],cwd=package,check=True)
