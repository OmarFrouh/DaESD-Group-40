import itertools
import json
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from case_data import MAX_REVISION, canonical_json, parse_handover_input
from database_cli import DATA, DATABASE, PROFILE_IDS, PROFILES, create_demo_database
from storage import CaseStore, OperationConflictError, StaleRevisionError, open_database


def change(**updates):
    return {"incidentId": "INC-DEMO-01", "expectedRevision": 3, "owner": "B",
            "operationId": "test:save", "changeKind": "recordCommunication",
            "records": [{"recordId": "NEW", "kind": "notificationResults", "data": {"status": "pending"}}],
            **updates}


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def fixture(self, profile="confirmed", filename="demo.sqlite"):
        path = self.root / filename
        create_demo_database(path, profile)
        store = CaseStore(path)
        self.addCleanup(store.close)
        return path, store

    def test_profiles_reproduce_sources(self):
        for profile in PROFILES.values():
            name = profile["profileId"]
            with self.subTest(name=name):
                path, store = self.fixture(name, name)
                expected = json.loads((DATA / profile["inputFile"]).read_text(encoding="utf-8"))
                case = store.read_case(expected["incidentId"])
                self.assertEqual(case["incident"], {**expected, "state": "open"})
                self.assertEqual(case["product"]["saleStatus"], expected["handover"]["saleStatus"])
                self.assertEqual([o["orderId"] for o in case["orders"]],
                                 [] if name == "no-matches" else ["ORD-01", "ORD-02", "ORD-03"])
                kinds = [r["kind"] for r in case["records"]]
                self.assertEqual(kinds.count("lookup"), int(name != "lookup-not-run"))
                self.assertEqual(kinds.count("notificationAttempt"), 2 if name == "review-only" else 0)
                self.assertNotIn("reviewDecision", kinds)
                self.assertTrue(all(r["data"]["fictionalSeed"] for r in case["records"]))
                self.assertLessEqual(set(expected["handover"]["evidenceReferences"]),
                                     {r["recordId"] for r in case["records"]})
                self.assertEqual(case["schemaVersion"], 2)
                self.assertEqual(case["journal"], [])
                with closing(open_database(path, True)) as db:
                    self.assertEqual(db.execute("SELECT count(*) FROM case_changes").fetchone()[0], 1)
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                    self.assertIsNone(db.execute("PRAGMA foreign_key_check").fetchone())

    def test_catalog_matches_source(self):
        _, store = self.fixture("catalog")
        catalog = json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))
        self.assertIsNone(store.read_case("INC-DEMO-01"))
        for table, columns, id_column in (
            ("producers", "producer_id AS producerId, name", "producer_id"),
            ("products", "product_id AS productId, producer_id AS producerId, name", "product_id"),
            ("customers", "customer_id AS customerId, name, email", "customer_id"),
            ("orders", "order_id AS orderId, customer_id AS customerId, fulfilment_status AS fulfilmentStatus", "order_id")
        ):
            rows = [dict(r) for r in store.db.execute(f"SELECT {columns} FROM {table} ORDER BY {id_column}")]
            if table == "orders":
                for order in rows:
                    order["productIds"] = [r[0] for r in store.db.execute(
                        "SELECT product_id FROM order_items WHERE order_id = ? ORDER BY product_id", (order["orderId"],))]
            self.assertEqual(rows, catalog[table])

    def test_creation_and_open_are_non_destructive(self):
        path, _ = self.fixture()
        original = path.read_bytes()
        with self.assertRaises(FileExistsError):
            create_demo_database(path, "catalog")
        with self.assertRaisesRegex(ValueError, "Unknown profile"):
            create_demo_database(path, "typo")
        self.assertEqual(path.read_bytes(), original)
        missing = self.root / "missing"
        with self.assertRaises(FileNotFoundError):
            CaseStore(missing)
        self.assertFalse(missing.exists())
        missing.touch()
        with self.assertRaisesRegex(ValueError, "unrelated"):
            open_database(missing)

    def test_cli_backup_migration_and_integrity_exit(self):
        path = self.root / "v1.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.executescript((DATABASE / "schema.sql").read_text(encoding="utf-8"))
            db.executescript((DATABASE / "seed.sql").read_text(encoding="utf-8"))

        def cli(command):
            return subprocess.run([sys.executable, str(Path(__file__).with_name("database_cli.py")),
                                   command, "--path", str(path)], capture_output=True, text=True, check=False)

        migrated = cli("migrate")
        self.assertEqual(migrated.returncode, 0, migrated.stderr)
        backup = json.loads(migrated.stdout.splitlines()[0])["backupPath"]
        with closing(open_database(backup, True)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
        self.assertIsNone(json.loads(cli("migrate").stdout.splitlines()[0])["backupPath"])
        self.assertEqual(cli("inspect").returncode, 0)
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            db.execute("PRAGMA foreign_keys = OFF")
            db.execute("INSERT INTO orders VALUES ('BROKEN','ABSENT',NULL)")
        broken = cli("inspect")
        self.assertEqual(broken.returncode, 1)
        self.assertTrue(json.loads(broken.stdout)["foreignKeyErrors"])

    def test_replay_stale_validation_and_append_only_history(self):
        path, store = self.fixture()
        request = change()
        seen = []
        result = store.save_change(request, lambda case: seen.append(case["incident"]["incidentRevision"]))
        self.assertEqual(seen, [3])
        self.assertEqual(result, {"savedRevision": 4, "currentRevision": 4, "recordIds": ["NEW"], "replayed": False})
        with CaseStore(path) as other:
            with self.assertRaises(StaleRevisionError):
                other.save_change(change(operationId="loser"))
            other.save_change(change(operationId="second", expectedRevision=4, records=[]))
            self.assertEqual(other.list_records("INC-DEMO-01", "notificationResults")[0]["data"], {"status": "pending"})
            self.assertEqual(other.save_change(request, lambda case: self.fail("replay revalidated")),
                             {**result, "currentRevision": 5, "replayed": True})
            with self.assertRaises(OperationConflictError):
                other.save_change(change(changeKind="different"))
            for sql in ("UPDATE case_records SET data_json='{}' WHERE record_id='NEW'",
                        "DELETE FROM case_changes WHERE revision=4",
                        "UPDATE incidents SET revision=revision+2"):
                with self.assertRaises(sqlite3.IntegrityError):
                    other.db.execute(sql)
        self.assertEqual(store.changes_since("INC-DEMO-01", 3),
                         [{"revision": 4, "operationId": "test:save"}, {"revision": 5, "operationId": "second"}])

    def test_validate_callback_rolls_back(self):
        _, store = self.fixture()
        with self.assertRaisesRegex(ValueError, "return no value"):
            store.save_change(change(), lambda case: True)
        self.assertEqual(store.save_change(change())["savedRevision"], 4)

    def test_ownership_listing_and_link_failure_roll_back(self):
        _, store = self.fixture()
        handover = store.get_incident("INC-DEMO-01")["handover"]
        with self.assertRaisesRegex(ValueError, "other functionality"):
            store.save_change(change(records=[{"kind": "investigation", "recordId": "BAD", "data": {}}]))
        with self.assertRaisesRegex(ValueError, "B cannot change"):
            store.save_change(change(handover={**handover, "riskFinding": "noRisk"}))
        listing = change(owner="A", handover={**handover, "saleStatus": "available"}, records=[])
        with self.assertRaisesRegex(ValueError, "actual listing"):
            store.save_change(listing)
        record = {"recordId": "NEW", "kind": "containment", "data": {},
                  "links": [{"targetRecordId": "MISSING", "relation": "evidence"}]}
        with self.assertRaisesRegex(sqlite3.IntegrityError, "FOREIGN KEY"):
            store.save_change({**listing, "productSaleStatus": "available", "records": [record]})
        self.assertEqual(store.read_case("INC-DEMO-01")["product"]["saleStatus"], "suspended")
        self.assertEqual(store.save_change({**listing, "productSaleStatus": "available"})["savedRevision"], 4)

    def test_bounded_revision_sequences(self):
        for i, commands in enumerate(itertools.product(("save", "retry", "stale", "duplicate"), repeat=3)):
            with self.subTest(commands=commands):
                _, store = self.fixture(filename=str(i))
                current, last = 3, None
                for step, cmd in enumerate(commands):
                    record = {"recordId": str(step), "kind": "followUp", "data": {}}
                    request = change(operationId=str(step), expectedRevision=current, records=[record])
                    if cmd == "save":
                        store.save_change(request)
                        current += 1
                        last = request
                    elif cmd == "retry" and last:
                        self.assertTrue(store.save_change(last)["replayed"])
                    elif cmd == "stale":
                        with self.assertRaises(StaleRevisionError):
                            store.save_change({**request, "expectedRevision": current + 1})
                    else:
                        with self.assertRaises(sqlite3.IntegrityError):
                            store.save_change({**request, "records": [record, record]})
                    self.assertEqual(store.get_incident("INC-DEMO-01")["incidentRevision"], current)
                    self.assertEqual(len(store.list_records("INC-DEMO-01", "followUp")), current - 3)


class ContractTests(unittest.TestCase):
    def test_handover_validation_and_copy(self):
        raw = json.loads((DATA / PROFILES["confirmed"]["inputFile"]).read_text(encoding="utf-8"))
        for bad in (0, -1, 1.5, "3", True, MAX_REVISION + 1):
            with self.assertRaises(ValueError):
                parse_handover_input({**raw, "incidentRevision": bad})
        handover = raw["handover"]
        for key in ("evidenceReferences", "uncertainties", "outstandingActions"):
            for bad in (None, [None], "text"):
                with self.assertRaises(ValueError):
                    parse_handover_input({**raw, "handover": {**handover, key: bad}})
        parsed = parse_handover_input({**raw, "extra": "x", "handover": {**handover, "extra": "y"}})
        self.assertEqual(parsed, raw)
        parsed["handover"]["orderLinks"].clear()
        self.assertTrue(handover["orderLinks"])

    def test_canonical_json_matches_shared_id_encoding(self):
        self.assertEqual(canonical_json({"z": 1, "a": [True, 1.0, None]}), '{"a":[true,1,null],"z":1}')
        for value, expected in ((-0.0, "0"), (1e-6, "0.000001"), (1e-7, "1e-7"),
                                (1e20, "100000000000000000000"), (1e21, "1e+21")):
            self.assertEqual(canonical_json(value), expected)
        for bad in (float("nan"), float("inf"), object(), (1,), {1: "x"}):
            with self.assertRaises(ValueError):
                canonical_json(bad)


if __name__ == "__main__":
    unittest.main()
