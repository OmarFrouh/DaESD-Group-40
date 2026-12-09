# Shared SQLite database

`schema.sql` defines the catalog, incidents and case history. The [notification journal migration](migrations/002-notification-journal.sql) adds durable notification operation IDs and results. `seed.sql` plus the selected [fictional profile](../b/examples/demo-data/scenario-profiles.json) provide rehearsal data.

The [demo launcher](../README.md#start-the-system-macos-windows-linux) creates the `catalog` profile and applies A’s additional tables and seed. The manual setup does the same through `python3 brfn-system/run_demo.py prepare`. Both workers share the same absolute `BRFN_DB_PATH`. A records intake, producer evidence, findings and containment. B records notification attempts, follow-up and review. Case updates check the revision and save records and their links in the same transaction. A checks the saved review directly before closing the case.

From the repository root, run `python3 brfn-system/b/workers/database_cli.py inspect --path PATH` to check integrity and foreign keys. Use `migrate --path PATH` on the same CLI to back up a version 1 database and apply the notification journal migration. The `init --profile PROFILE --path PATH` command creates the latest schema and refuses to overwrite an existing file.
