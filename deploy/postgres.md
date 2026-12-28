# ShelterCart on Render with external PostgreSQL

Render free web services lose local file changes on restart. Use a persistent PostgreSQL service such as Neon. Keep the database URL in secrets only. This guide migrates storage and does not publish the application.

## First transfer

1. Create an empty PostgreSQL database for ShelterCart. Use the direct connection URL including the provider's TLS settings.
2. Pause local redemptions and keep the SQLite file for rollback. Do this before starting the hosted API, which otherwise seeds a fresh catalogue.
3. In PowerShell at the repository root, run the following. Enter the direct URL only at the hidden prompt.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
$env:DATABASE_URL = [System.Net.NetworkCredential]::new('', (Read-Host 'PostgreSQL URL' -AsSecureString)).Password
try {
    .\.venv\Scripts\python.exe -m backend.postgres
} finally {
    Remove-Item Env:DATABASE_URL
}
~~~

The default source is backend/sheltercart.sqlite3. Pass a different SQLite path as the first argument if needed. The command opens schema v4 read-only, copies all five tables and verifies values before committing. It refuses initialized targets. A failed transfer rolls back the new schema. Never run this as a recurring deploy command.

## Cutover

Set DATABASE_URL in the Render web service environment before the first start. Use the provider's pooled TLS connection string for the same database. Run one API worker because unconfirmed matches live in memory. Confirm inventory, history and benchmarks against the source before resuming writes. Restart and confirm the same receipts remain. Never use a local SQLite file for live Render writes. For local development unset DATABASE_URL to use SQLite. After new PostgreSQL writes, reverting to the original SQLite file would lose those changes.

## Integration tests

Point TEST_POSTGRES_URL at a disposable local PostgreSQL database with schema creation privileges and run python -m pytest backend/tests. PostgreSQL tests use separate generated schemas. Never use production credentials for tests.
