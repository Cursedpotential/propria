import importlib.util
from pathlib import Path
import unittest
import httpx

spec=importlib.util.spec_from_file_location("memory_ab_runner",Path(__file__).resolve().parents[1]/"scripts/memory_ab/runner.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class MemoryAbTests(unittest.TestCase):
    def adapter(self,backend):
        return m.Adapter(backend,"http://test.invalid","token",context="ctx",user="agent-run1",scope="propria/eval/run1",run_id="run1")
    def test_time_axes_are_not_conflated(self):
        check={"query":"relay?","valid_as_of":"2026-01-01T00:00:00Z"}
        self.assertEqual(self.adapter("brain").recall(check)[1]["asOf"],check["valid_as_of"])
        with self.assertRaises(m.Unsupported):self.adapter("surreal-agent-memory").recall(check)
        known={"query":"relay?","knowledge_as_of":"2026-01-01T00:00:00Z"}
        self.assertEqual(self.adapter("surreal-agent-memory").recall(known)[1]["asOf"],known["knowledge_as_of"])
        with self.assertRaises(m.Unsupported):self.adapter("brain").recall(known)
        with self.assertRaises(m.Unsupported):self.adapter("propria-custom-memory").recall(known)
    def test_native_official_batch_and_token(self):
        a=self.adapter("surreal-agent-memory")
        path,body=a.remember({"id":"t1","text":"Synthetic memory text","observed_at":"2026-01-01T00:00:00Z","source":"fixture://t1"})
        self.assertEqual(body["scopes"],[["propria/eval/run1"]]);self.assertEqual(body["extract"],"whole_conversation")
        def handler(request):
            self.assertEqual(request.headers["Authorization"],"Bearer token")
            self.assertTrue(request.headers["Idempotency-Key"].startswith("run1-"))
            return httpx.Response(202,json={"sessionId":"native","turnIds":["one"]})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:result=a.call(client,path,body)
        self.assertEqual(result["native"]["turnIds"],["one"]);self.assertEqual(result["http_status"],202)
        self.assertGreaterEqual(result["latency_ms"],0)
    def test_failed_prepare_stops_subsequent_writes(self):
        fixture={"turns":[{"id":str(i),"text":"Synthetic memory text","source":"fixture://source","observed_at":"2026-01-01T00:00:00Z"} for i in range(2)]}
        requests=[]
        def fail(request):requests.append(request);return httpx.Response(403,json={"native":"denied"})
        with httpx.Client(transport=httpx.MockTransport(fail)) as client:rows=m.execute(self.adapter("brain"),fixture,"prepare",client)
        self.assertEqual(len(requests),1);self.assertEqual(rows[0]["native"],{"native":"denied"})
    def test_unsupported_temporal_read_never_contacts_endpoint(self):
        fixture={"checks":[{"id":"temporal","query":"relay?","valid_as_of":"2026-01-01T00:00:00Z"}]}
        with httpx.Client(transport=httpx.MockTransport(lambda _:self.fail("unexpected network"))) as client:
            rows=m.execute(self.adapter("surreal-agent-memory"),fixture,"read",client)
        self.assertEqual(rows[0]["status"],"unsupported");self.assertNotIn("checks",rows[0])
    def test_isolated_target_required(self):
        with self.assertRaises(ValueError):m.Adapter("brain","http://test.invalid","token",scope="production",user="owner",run_id="run1")
    def test_mechanical_current_order_and_provenance(self):
        self.assertTrue(m.score({"results":[{"claim":"amber relay, replacing violet; fixture://t2"}]},{"current_markers":["amber"],"prior_markers":["violet"],"provenance_markers":["fixture://t2"]})["current_precedes_prior"])
        self.assertFalse(m.score({"results":[{"claim":"violet then amber"}]},{"current_markers":["amber"],"prior_markers":["violet"]})["current_precedes_prior"])

    def test_echo_and_trace_cannot_score(self):
        check={"current_markers":["amber"],"provenance_markers":["fixture://t2"]}
        result=m.score({"trace":{"query":"amber fixture://t2"},"results":[{"metadata":"amber fixture://t2"}]},check)
        self.assertEqual(result["status"],"unsupported")
        self.assertNotIn("current_present",result)
    def test_official_prepare_is_one_whole_conversation(self):
        fixture={"turns":[{"id":"t"+str(i),"text":"Synthetic memory text","source":"fixture://"+str(i),"observed_at":"2026-01-01T00:00:00Z"} for i in range(2)]}
        calls=[]
        def handler(request):
            import json
            calls.append(json.loads(request.content));return httpx.Response(200,json={"sessionId":"one"})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            rows=m.execute(self.adapter("surreal-agent-memory"),fixture,"prepare",client)
        self.assertEqual(len(calls),1);self.assertEqual(len(calls[0]["messages"]),2)
        self.assertEqual(len(rows[0]["source_associations"]),2)
    def test_invalid_fixture_and_unknown_time_fields(self):
        turn={"id":"same","text":"text","source":"fixture://one","observed_at":"2026-01-01T00:00:00Z"}
        with self.assertRaises(ValueError):m.validate_fixture({"turns":[turn,turn]})
        with self.assertRaises(ValueError):m.validate_timestamp("2026-01-01T00:00:00")
        for key in ("system_as_of","asOf","unexpected_time"):
            with self.assertRaises(m.Unsupported):self.adapter("brain").recall({"query":"test",key:"2026-01-01T00:00:00Z"})

    def test_diagnostic_known_time_empty_result_is_unscored(self):
        fixture={"checks":[{"id":"known-january","query":"relay?","knowledge_as_of":"2026-01-15T00:00:00Z","diagnostic":True}]}
        with httpx.Client(transport=httpx.MockTransport(lambda _:httpx.Response(200,json={"results":[]}))) as client:
            rows=m.execute(self.adapter("surreal-agent-memory"),fixture,"read",client)
        self.assertEqual(rows[0]["status"],"ok")
        self.assertEqual(rows[0]["checks"]["status"],"unscored")
        self.assertNotIn("current_present",rows[0]["checks"])

if __name__=="__main__":unittest.main()
