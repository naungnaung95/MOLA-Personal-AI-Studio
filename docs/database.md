# Database
Revision 001 reads cloud/api/schema.sql. Keep that file immutable for later revisions. Owner keys tie projects, characters, prompt history, jobs, payments and files together. Available credits equal balance less reserved. Reconcile by summing delta and held per owner in wallet_transactions and comparing both totals with wallets. PostgreSQL triggers reject updates and deletes on ledger, audit and provider usage rows.

Take a verified backup before changes. Roll back by restoring to a separate database, checking ledger totals and matching media, then switching only after approval. No automatic downgrade. Plans, subscriptions, multiple references and persistent settings need new migrations. There is no legacy database import.

Revision 002 adds a nullable recovery digest for existing accounts. Run alembic upgrade head through the migration container before starting this API.

Revision 003 adds append-only manual_transactions with owner, operator, unique reference, signed credit delta and whole MMK amount. The credit ledger and audit event commit together with each record. Legacy payment rows remain readable and reviewable. New submissions use the admin-only route.
