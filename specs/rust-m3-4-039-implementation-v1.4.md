# 4-039. Уточнение реализации v1.4

CD-R03/R04. В managed-сценарии с двумя физическими шагами V2 history после recovery и terminal reopen содержит ровно одно служебное сообщение type synthetic, metadata.notice=restart, description="Continuing after restart", text="The server restarted while you were working. Continue from where you left off without repeating completed work.". Непустой ID отличается от ID исходного User и Assistant; time.created числовой. При повторном открытии весь публичный объект сохраняется. Остальные критерии из v1–v1.3 в силе.

Источник: принятый Original 2.3.2, specs/evidence/rust-m3-crash-owned-work/original.json. В сохранённый native restart notice добавить наблюдаемое поле metadata. Сохранить исходную форму сообщений для native Session и провайдера.
