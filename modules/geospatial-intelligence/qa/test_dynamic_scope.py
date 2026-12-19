"""Synthetic scope regression; no real database or GPS data."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "hosted"),
               str(Path(__file__).resolve().parent.parent / "release")]
import adapter
from registry import OPS


class DynamicScope(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / "connections.json"
        password = Path(self.tmp.name) / "password"
        password.write_text("synthetic")
        path.write_text(json.dumps({"connections": [{
            "profile": "test_profile", "engine": "surrealdb", "endpoint": "https://example.invalid/rpc",
            "username": "test_operator", "credential_file": str(password),
            "auth_namespace": "test_namespace"
        }]}))
        self.env = patch.dict(os.environ, {"GEO_CONNECTIONS_FILE": str(path)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.db = {}
        self.p = patch.object(adapter, "rpc", side_effect=self.rpc)
        self.p.start()
        self.addCleanup(self.p.stop)

    def rpc(self, config, namespace, database, method, params):
        self.assertEqual(config.profile, "test_profile")
        self.assertEqual(namespace, "test_namespace")
        if method == "version":
            return "synthetic"
        sql, bound = params
        self.assertEqual(method, "query")
        result = None
        if sql == "INFO FOR NS;":
            self.assertIsNone(database)
            result = {"databases": dict.fromkeys(self.db)}
        elif sql.startswith("DEFINE DATABASE "):
            self.assertIsNone(database)
            self.db[sql.split("\x60")[1]] = {}
        elif sql.startswith("REMOVE DATABASE "):
            self.assertIsNone(database)
            del self.db[sql.split("\x60")[1]]
        elif sql == "RETURN [session::ns(), session::db()];":
            result = [namespace, database]
        elif sql == "INFO FOR DB;":
            result = {"tables": {}}
        elif sql == "CREATE sentinel:one SET value=$value;":
            self.db[database]["value"] = bound["value"]
            result = [{"value": bound["value"]}]
        elif sql == "SELECT * FROM sentinel;":
            result = [self.db[database].copy()] if self.db[database] else []
        else:
            self.fail("unexpected query " + sql)
        return [{"status": "OK", "result": result}]

    def create(self, database):
        return adapter.database_create(adapter.DatabaseTarget(profile="test_profile",
               namespace="test_namespace", database=database)).name

    def test_new_targets_discover_and_isolate_without_reimport(self):
        a = self.create("new_a")
        b = self.create("new_b")
        self.assertEqual({p.name for p in adapter.deployments(adapter.Empty()).deployments}, {a, b})
        for name, value in ((a, 11), (b, 22)):
            result = adapter.connect(adapter.Target(name=name))
            self.assertEqual(result.name, name)
            reply = adapter.query(adapter.Statement(name=name, query="CREATE sentinel:one SET value=$value;",
                                                    parameters={"value": value}))
            self.assertEqual(reply.database, name.split("/")[-1])
        c = self.create("new_c")
        self.assertEqual({p.name for p in adapter.deployments(adapter.Empty()).deployments}, {a,b,c})
        for name, value in ((a,11),(b,22),(c,None)):
            reply = adapter.query(adapter.Statement(name=name, query="SELECT * FROM sentinel;"))
            self.assertEqual(reply.statements[0]["result"], [{"value":value}] if value else [])
        for database in ("new_a", "new_b", "new_c"):
            result = adapter.database_retire(adapter.DatabaseTarget(profile="test_profile",
                     namespace="test_namespace", database=database))
            self.assertFalse(result.exists)
        self.assertEqual(self.db, {})

    def test_schema_unconstrained_by_target_names(self):
        for name in ("connect", "query", "verify_writes"):
            schema = OPS[name][3]["input_schema"]["properties"]["name"]
            self.assertNotIn("const", schema)
            self.assertNotIn("enum", schema)
            self.assertEqual(schema["type"], "string")

    def test_reject_scope_change(self):
        with self.assertRaises(ValueError):
            adapter.selection("test_profile/another_namespace/database")
        with self.assertRaises(ValueError):
            adapter.validate_query("RETURN 1; USE DB another;")
        adapter.validate_query("RETURN 'USE'; -- USE is a comment")

    def test_database_scope_not_operator(self):
        config = adapter.ConnectionConfig(profile="db_only", engine="surrealdb",
            endpoint="https://example.invalid/rpc", username="test",
            credential_file="not-read", auth_namespace="test_namespace", auth_database="one")
        self.assertEqual(adapter.databases(config, "test_namespace"), ["one"])
        with self.assertRaises(ValueError):
            adapter.check_scope(config, "test_namespace", "two")


if __name__ == "__main__":
    unittest.main()
