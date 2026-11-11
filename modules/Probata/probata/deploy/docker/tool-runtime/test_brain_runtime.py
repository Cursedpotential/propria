import unittest
from brain_start import enabled, runtime_env

class RuntimeConfigTests(unittest.TestCase):
    def valid(self):
        return dict(BRAIN_RUNTIME_PROFILE="propria-hosted-v1", BRAIN_SCHEMA_BOOTSTRAP_ENABLED="true",
                    SURREALDB_URL="wss://hosted.example/rpc", SURREALDB_NAMESPACE="brain",
                    SURREALDB_SYSTEM_DATABASE="brain_system", SURREALDB_TENANT_PREFIX="brain_tenant_",
                    SURREALDB_USERNAME="brain_owner", SURREALDB_PASSWORD="test-secret",
                    SURREALDB_SCOPED_USER="brain_caller", SURREALDB_SCOPED_PASS="test-secret",
                    FORGET_HMAC_KEY="x"*32, BRAIN_API_KEYS='[{"keyHash":"hash","companyId":"tenant","scopes":["read"]}]',
                    OPENAI_API_KEY="test-key", OPENAI_BASE_URL="http://100.72.169.40:4110/v1",
                    OPENAI_CHAT_MODEL="default", EMBEDDER_PROVIDER="nvidia",
                    NVIDIA_API_KEY="test-nvidia", NVIDIA_BASE_URL="https://integrate.api.nvidia.com/v1",
                    EVIDENCE_STORAGE_SCHEME="surrealfs", EVIDENCE_SURREALFS_DAV_URL="http://hosted.example/surrealfs-dav",
                    EVIDENCE_SURREALFS_DAV_PASSWORD="test-dav")

    def test_disabled_default(self):
        self.assertFalse(enabled({}))

    def test_missing_config_rejected(self):
        with self.assertRaises(ValueError): runtime_env({})

    def test_fixed_loopback_namespace_auth_and_free_overrides(self):
        result=runtime_env(self.valid())
        self.assertEqual((result["HOST"],result["PORT"],result["SURREALDB_AUTH_LEVEL"]), ("127.0.0.1","8091","namespace"))
        self.assertEqual(result["ENTITY_JUDGE_MODEL"],result["OPENAI_CHAT_MODEL"])

    def test_owner_rules_forced(self):
        result=runtime_env(self.valid())
        self.assertEqual((result["PII_REDACTION_ENABLED"],result["CANDIDATE_RETENTION_DAYS"],result["CHAT_ROUTE_NLI_ENABLED"]),
                         ("0","0","false"))

    def test_existing_remote_tailnet_transports_and_surrealfs(self):
        for scheme in ("http", "ws", "https", "wss"):
            env=self.valid();env["SURREALDB_URL"]=scheme+"://100.101.102.103:8000/rpc"
            result=runtime_env(env)
            self.assertEqual(result["EVIDENCE_STORAGE_SCHEME"], "surrealfs")
            self.assertEqual(result["EVIDENCE_SURREALFS_DAV_PASSWORD"], "test-dav")

    def test_dangerous_targets_or_paid_fallback_fail_closed(self):
        for key,value in [("SURREALDB_URL","ws://localhost:8000"),("SURREALDB_NAMESPACE","intake"),
                          ("SURREALDB_NAMESPACE","probata"),("SURREALDB_NAMESPACE","bad-ns"),
                          ("OPENAI_BASE_URL","https://openrouter.ai/api/v1/x"),("OPENAI_BASE_URL","http://u:p@100.72.169.40:4110/v1"),
                          ("SURREALDB_SYSTEM_DATABASE","system"),("SURREALDB_TENANT_PREFIX","co_"),
                          ("SURREALDB_USERNAME","root"),("BRAIN_SCHEMA_BOOTSTRAP_ENABLED","false"),
                          ("OPENAI_CHAT_MODEL","openai/gpt-4o"),("OPENAI_FALLBACK_API_KEY","secret"), ("SURREALDB_URL","http://0.0.0.0:8000"),
                          ("EVIDENCE_STORAGE_SCHEME","fs"), ("EVIDENCE_SURREALFS_DAV_URL","https://hosted.example/other"),
                          ("EVIDENCE_SURREALFS_DAV_PASSWORD","bad\npassword")]:
            with self.subTest(key=key):
                env=self.valid();env[key]=value
                with self.assertRaises(ValueError):runtime_env(env)

if __name__ == "__main__": unittest.main()
