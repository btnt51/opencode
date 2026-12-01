# Общий публичный контракт Job API, 4-020, v1.1

В opencode_rust::job использовать std::collections::BTreeMap, std::future::Future, std::path::Path, std::pin::Pin, std::time::Duration. Все перечисленные поля публичны. Типы данных поддерживают Clone, Debug, PartialEq, статусы и Recovery также Eq.

```rust
pub type Work = Pin<Box<dyn Future<Output = Result<String, String>> + Send + 'static>>;
pub enum Status { Running, Completed, Error, Cancelled }
pub enum Recovery { Shell { session_id: String, shell_id: String, command: String } }
pub struct StartInput {
    pub id: String,
    pub job_type: String,
    pub title: Option<String>,
    pub metadata: Option<BTreeMap<String, serde_json::Value>>,
    pub recovery: Option<Recovery>,
}
pub struct Info {
    pub id: String,
    pub job_type: String,
    pub title: Option<String>,
    pub status: Status,
    pub started_at: u64,
    pub completed_at: Option<u64>,
    pub output: Option<String>,
    pub error: Option<String>,
    pub metadata: Option<BTreeMap<String, serde_json::Value>>,
    pub notification_id: Option<String>,
}
pub struct WaitResult { pub info: Option<Info>, pub timed_out: bool }
pub struct Background {
    pub id: String,
    pub notification_id: String,
    pub recovery: Recovery,
    pub status: Status,
    pub output: Option<String>,
    pub error: Option<String>,
}
pub enum JobError { InvalidInput, Storage }
```

JobError реализует Display и std::error::Error. JobRuntime opaque, Clone + Send + Sync.

```rust
impl JobRuntime {
    pub fn open(profile: &Path) -> Result<Self, JobError>;
    pub async fn start(&self, input: StartInput, work: Work) -> Result<Info, JobError>;
    pub async fn get(&self, id: &str) -> Result<Option<Info>, JobError>;
    pub async fn wait(&self, id: &str, timeout: Option<Duration>) -> Result<WaitResult, JobError>;
    pub async fn background(&self, id: &str) -> Result<Option<Info>, JobError>;
    pub async fn pending_background(&self) -> Result<Vec<Background>, JobError>;
    pub async fn complete_background(&self, notification_id: &str) -> Result<(), JobError>;
}
```

Profile — абсолютный путь существующей native Session DB, тот же, что у serve --db. Для /owned/session.sqlite companion job storage — /owned/session.sqlite.jobs.sqlite; отсутствие companion даёт пустой HTTP список. Метки времени — миллисекунды Unix epoch. Wait(None) ждёт terminal, Some(Duration::ZERO) сразу наблюдает состояние, у unknown id info:None/timed_out:false. Completed background остаётся outstanding до complete_background; чтение не считается acknowledgment. Для проверяемого профиля используются уникальные непустые ID, тип test без recovery либо shell с согласованным декларативным descriptor. Строка command — данные владельца, исполнения нет. Cancelled зарезервирован, ручная отмена — отдельный лист.

Неизменённый OpenCode.make({baseUrl,headers}) из @opencode/client 2.3.2 вызывает client.experimental.job.list({sessionID,kind:"shell",status:"running"}). Метод возвращает массив JobInfo, wire GET /api/experimental/job → 200 {data:[...]}. Прямые владельцы; фильтры sessionID/kind/status; descendants false/отсутствует. descendants:true должен явно сообщать об отсутствии поддержки. Неизвестная запрошенная Session — 404. При отсутствии записей известного другого kind список пуст. В Shell JobInfo входят kind, id/sessionID/shellID/command/status/time.started, terminal time.completed, optional title. Output доступен владельцу через Job API.
