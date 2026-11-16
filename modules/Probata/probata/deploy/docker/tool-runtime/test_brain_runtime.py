import hashlib
import json
import os
import tempfile
import unittest
from brain_start import enabled, load_secret_files, runtime_env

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

    def valid_s3(self):
        env = self.valid()
        for key in ("EVIDENCE_SURREALFS_DAV_URL", "EVIDENCE_SURREALFS_DAV_PASSWORD"):
            env.pop(key)
        env.update(EVIDENCE_STORAGE_SCHEME="s3", EVIDENCE_S3_BUCKET="salem-data",
                   EVIDENCE_S3_PREFIX="vault/propria-containers/.brain", EVIDENCE_S3_ENDPOINT="https://s3.example.test",
                   EVIDENCE_S3_REGION="us-west-004", EVIDENCE_S3_ACCESS_KEY_ID="id", EVIDENCE_S3_SECRET_ACCESS_KEY="secret")
        return env

    def test_disabled_default(self):
        self.assertFalse(enabled({}))

    def test_missing_config_rejected(self):
        with self.assertRaises(ValueError): runtime_env({})

    def test_fixed_loopback_namespace_auth_and_free_overrides(self):
        result=runtime_env(self.valid())
        self.assertEqual((result["HOST"],result["PORT"],result["SURREALDB_AUTH_LEVEL"]), ("127.0.0.1","8091","namespace"))
        self.assertEqual(result["ENTITY_JUDGE_MODEL"],result["OPENAI_CHAT_MODEL"])

    def test_listen_host_setting_for_own_container(self):
        env=self.valid();env.update(BRAIN_LISTEN_HOST="0.0.0.0", BRAIN_LISTEN_PORT="8091")
        self.assertEqual((runtime_env(env)["HOST"], runtime_env(env)["PORT"]), ("0.0.0.0", "8091"))
        for key,value in [("BRAIN_LISTEN_HOST","100.91.190.107"),("BRAIN_LISTEN_HOST","::"),("BRAIN_LISTEN_PORT","80"),
                          ("BRAIN_LISTEN_PORT","x")]:
            with self.subTest(key=key, value=value):
                env=self.valid();env[key]=value
                with self.assertRaises(ValueError): runtime_env(env)

    def test_model_routes_default_and_brain_extract_only(self):
        for model in ("default", "brain-extract"):
            env=self.valid();env["OPENAI_CHAT_MODEL"]=model
            self.assertEqual(runtime_env(env)["SYNTHESIZE_MODEL"], model)
        for model in ("nemotron-fast", "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b", "openai/gpt-4o"):
            env=self.valid();env["OPENAI_CHAT_MODEL"]=model
            with self.assertRaises(ValueError): runtime_env(env)

    def test_owner_rules_forced(self):
        result=runtime_env(self.valid())
        self.assertEqual((result["PII_REDACTION_ENABLED"],result["CANDIDATE_RETENTION_DAYS"],result["CHAT_ROUTE_NLI_ENABLED"]),
                         ("0","0","false"))

    def test_hold_for_review_forced_on(self):
        """The Propria profile holds every candidate for review (B3; Claude Code · Opus 5.5 · 2026-11-16)."""
        env=self.valid();env["CANDIDATE_HOLD_FOR_REVIEW"]="0"
        self.assertEqual(runtime_env(env)["CANDIDATE_HOLD_FOR_REVIEW"], "1")

    def test_existing_remote_tailnet_transports_and_surrealfs(self):
        for scheme in ("http", "ws", "https", "wss"):
            env=self.valid();env["SURREALDB_URL"]=scheme+"://100.101.102.103:8000/rpc"
            result=runtime_env(env)
            self.assertEqual(result["EVIDENCE_STORAGE_SCHEME"], "surrealfs")
            self.assertEqual(result["EVIDENCE_SURREALFS_DAV_PASSWORD"], "test-dav")

    def test_s3_storage_accepted_without_dav(self):
        result=runtime_env(self.valid_s3())
        self.assertEqual((result["EVIDENCE_STORAGE_SCHEME"], result["EVIDENCE_S3_PREFIX"]), ("s3", "vault/propria-containers/.brain"))

    def test_s3_storage_refuses_unsafe_or_incomplete(self):
        for key,value in [("EVIDENCE_S3_BUCKET",""),("EVIDENCE_S3_PREFIX",""),("EVIDENCE_S3_PREFIX","/propria-containers"),
                          ("EVIDENCE_S3_PREFIX","vault/propria-containers/../x"),("EVIDENCE_S3_PREFIX","a//b"),
                          ("EVIDENCE_S3_ENDPOINT","http://s3.example.test"),("EVIDENCE_S3_SECRET_ACCESS_KEY",""),
                          ("EVIDENCE_STORAGE_SCHEME","fs")]:
            with self.subTest(key=key, value=value):
                env=self.valid_s3();env[key]=value
                with self.assertRaises(ValueError): runtime_env(env)

    def test_secret_files_fill_env_and_api_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle={"deployer_password":"dp","caller_password":"cp","forget_hmac":"fh","admin_key":"ak","agent_key":"gk"}
            files={"bundle.json":json.dumps(bundle),"b2.json":json.dumps({"access_key_id":"id","secret_access_key":"sk",
                   "endpoint_url":"https://s3.example.test","region":"r1"}),"litellm":"lk\n","nvidia":"nk"}
            for name,text in files.items():
                with open(os.path.join(tmp,name),"w") as stream: stream.write(text)
            env=load_secret_files({"BRAIN_CREDENTIALS_FILE":os.path.join(tmp,"bundle.json"),"BRAIN_COMPANY_ID":"context",
                                   "BRAIN_B2_CREDENTIALS_FILE":os.path.join(tmp,"b2.json"),
                                   "BRAIN_LITELLM_KEY_FILE":os.path.join(tmp,"litellm"),
                                   "BRAIN_NVIDIA_KEY_FILE":os.path.join(tmp,"nvidia")})
            self.assertEqual((env["SURREALDB_PASSWORD"],env["SURREALDB_SCOPED_PASS"],env["FORGET_HMAC_KEY"]),("dp","cp","fh"))
            self.assertEqual((env["OPENAI_API_KEY"],env["NVIDIA_API_KEY"],env["EVIDENCE_S3_REGION"]),("lk","nk","r1"))
            keys=json.loads(env["BRAIN_API_KEYS"])
            self.assertEqual([k["keyHash"] for k in keys],["sha256:"+hashlib.sha256(b"ak").hexdigest(),
                                                           "sha256:"+hashlib.sha256(b"gk").hexdigest()])
            self.assertEqual({k["companyId"] for k in keys},{"context"})
            self.assertIn("brain:read_pii", keys[0]["scopes"]); self.assertNotIn("brain:admin", keys[1]["scopes"])
            with self.assertRaises(ValueError):  # a missing bind source arrives as a directory
                load_secret_files({"BRAIN_LITELLM_KEY_FILE":tmp})
            with self.assertRaises(ValueError):  # conflicting sources
                load_secret_files({"BRAIN_LITELLM_KEY_FILE":os.path.join(tmp,"litellm"),"OPENAI_API_KEY":"other"})
            with self.assertRaises(ValueError):  # bundle needs a company id
                load_secret_files({"BRAIN_CREDENTIALS_FILE":os.path.join(tmp,"bundle.json")})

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
