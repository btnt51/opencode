# 4-024. Уточнение реализации v1.2

Экспорт из opencode_rust::session_store. Store открывает существующую закрытую БД. SessionStore::open(&Path) -> Result<SessionStore, SessionError>; SessionStore::for_session(&self, &str) -> SessionHandle<'_> без I/O; SessionHandle::synthetic(&self, SyntheticInput) -> Result<Admission, SessionError>. Проверка существования Session выполняется в synthetic.

Публичные поля SyntheticInput: id: String, text: String, description: Option<String>, metadata: Option<serde_json::Map<String,serde_json::Value>>, delivery: Delivery. Delivery::{Queue,Steer}. Поля Admission: id: String, session_id: String, created: u64, delivery: Delivery, payload: SyntheticPayload. Поля SyntheticPayload: text, description, metadata тех же типов. Ошибки SessionError::{NotFound, InvalidInput, Conflict, Storage}, unit variants с Debug/PartialEq/Eq. Delivery, Admission, SyntheticPayload реализуют Debug/PartialEq.

Pending retry возвращает первую admission целиком с исходными временем и режимом. Для уже доставленного сообщения — исходные поля projected Synthetic, его числовое время и запрошенный при повторе режим, как в Original promotedFromMessage. Состояние от повтора не меняется. При неизвестной Session операция возвращает NotFound. При совпадении глобального ID с другим типом или чужой Session возвращается Conflict.

Использовать существующие транзакции проекции и нормальный Session resume. Локальная операция выполняет только admission. Сохранить строгую проверку generation для Job.
