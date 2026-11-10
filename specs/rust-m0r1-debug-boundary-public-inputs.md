# Public input/action annex v0.4

| Case | Exact input |
| --- | --- |
| V01 | Copy E01 owned files/environment by manifest/file SHA. Change only OPENCODE_CONFIG=relative/explicit.json to OPENCODE_CONFIG=/sandbox/cwd/relative/explicit.json. Preserve custom config directory, inline content, present/absent variables and referenced text bytes. |
| V02 | Copy E04 JSON agent files/environment by verified hashes, unchanged. |
| V03 | Copy E05 Markdown files/environment by verified hashes, unchanged. |

Ordered sequence in each fresh case:

1. Server CLI ["serve","--service"].
2. Authenticated GET /api/integration?location%5Bdirectory%5D=%2Fsandbox%2Fcwd.
3. Authenticated GET /api/plugin?location%5Bdirectory%5D=%2Fsandbox%2Fcwd.
4. Authenticated GET /api/config?location%5Bdirectory%5D=%2Fsandbox%2Fcwd.
5. Authenticated GET /api/agent?location%5Bdirectory%5D=%2Fsandbox%2Fcwd.
6. CLI ["debug","config"].
7. CLI ["debug","agents"].
8. Repeat config GET.
9. Repeat agent GET.

Integration success marks the requested observation boundary. Every response,
including bounded startup attempts, is retained. Resulting records are discovery
observations until independently assessed and frozen in final paired briefs.
