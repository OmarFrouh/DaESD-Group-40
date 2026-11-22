# Shared SQLite database

`schema.sql` defines the catalog, incidents and case history. The [notification journal migration](migrations/002-notification-journal.sql) adds durable notification operation IDs and results. `seed.sql` plus the selected [fictional profile](../b/examples/demo-data/scenario-profiles.json) provide rehearsal data.

For the joint demo, use the `catalog` profile and apply A's additional tables and seed with `npm run db:init:a`. Run the commands from `demo/` as shown in the [demo setup](../README.md#seed-sqlite-and-deploy-the-models). Both workers share the same absolute `BRFN_DB_PATH`. A records intake, producer evidence, findings and containment. B records notification attempts, follow-up and review. Case updates check the revision and save records and their links in the same transaction. A checks the saved review directly before closing the case.

`npm run db:inspect` checks database integrity and foreign keys. `npm run db:migrate` creates a backup before applying the additive migration to an existing compatible database. A fresh `db:init` creates the latest schema and refuses to overwrite any file. Use a fresh path for each rehearsal.
