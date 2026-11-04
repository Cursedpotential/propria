"""Sequential, source-preserving memory comparisons. No implicit writes or judge."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import quote, urlparse

import httpx

BACKENDS = ("brain", "surreal-agent-memory", "propria-custom-memory")


class Unsupported(ValueError):
    pass


def safe_segment(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Identity/run segments must contain only letters, digits, underscore or dash")
    return value


def native_contents(native):
    """Only ordered claim/fact payloads count; metadata and echoes never do."""
    if not isinstance(native, dict):
        return None
    hits = native.get("results", native.get("hits"))
    if not isinstance(hits, list):
        return None
    contents=[]
    for hit in hits:
        if not isinstance(hit,dict):
            continue
        if isinstance(hit.get("claim"),str):
            contents.append(hit["claim"])
        facts=hit.get("facts")
        if isinstance(facts,list):
            for fact in facts:
                if isinstance(fact,dict) and isinstance(fact.get("object"),str):
                    contents.append(fact["object"])
    return contents or None


def score(native, check):
    contents=native_contents(native)
    if contents is None:
        return {"status":"unsupported", "reason":"No recognized ordered claim/fact contents"}
    text="\n".join(contents).casefold()
    current=[text.find(x.casefold()) for x in check.get("current_markers",[]) if x.casefold() in text]
    prior=[text.find(x.casefold()) for x in check.get("prior_markers",[]) if x.casefold() in text]
    return {"status":"scored", "method":"mechanical-ordered-claim-content",
            "current_present":bool(current),
            "current_precedes_prior":bool(current) and (not prior or min(current)<min(prior)),
            "provenance_markers_present":None,
            "provenance_status":"unsupported: dedicated provenance walk required"}


def validate_fixture(fixture):
    seen=set()
    for turn in fixture.get("turns",[]):
        key=safe_segment(turn["id"])
        if key in seen:raise ValueError("Duplicate fixture turn id")
        seen.add(key)
        validate_timestamp(turn["observed_at"])
        if not isinstance(turn.get("text"),str) or not turn["text"].strip():raise ValueError("Turn text required")
        if not isinstance(turn.get("source"),str) or not turn["source"].strip():raise ValueError("Turn source required")


def validate_timestamp(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})",value):
        raise ValueError("Timestamp must be RFC3339 with explicit timezone")
    datetime.datetime.fromisoformat(value.replace("Z","+00:00"))


class Adapter:
    def __init__(self, backend, endpoint, token, *, context=None, user=None, scope=None, run_id=None):
        if backend not in BACKENDS:
            raise ValueError("Unknown backend")
        parsed=urlparse(endpoint)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Explicit http(s) API endpoint without embedded credentials required")
        if not token:
            raise ValueError("Explicit token required")
        self.backend,self.endpoint,self.token=backend,endpoint.rstrip("/"),token
        self.context,self.user,self.scope,self.run_id=context,user,scope,run_id
        safe_segment(run_id or "")
        if not scope or not scope.endswith("/"+run_id):
            raise ValueError("Explicit isolated scope must end in /<run-id>")
        if backend == "brain" and (not user or not user.endswith("-"+run_id)):
            raise ValueError("Brain requires explicit isolated user ending in -<run-id>")
        if backend == "surreal-agent-memory":
            safe_segment(context or "")
        if backend == "propria-custom-memory" and not re.fullmatch(r"propria(/[a-z0-9_-]+)+",scope):
            raise ValueError("Custom memory requires an isolated propria/... scope")

    def remember(self, turn):
        if self.backend == "brain":
            return "/v1/ingest/mention", {"text":turn["text"],"userId":self.user,"emittedAt":turn["observed_at"],
                "contextRef":{"vertical":"chat", "conversationId":self.run_id,
                              "messageId":self.run_id+"-"+safe_segment(turn["id"])}}
        if self.backend == "propria-custom-memory":
            return "/memory/remember", {"kind":"observation","claim":turn["text"],"evidence":turn["source"],
                 "agent":"memory-ab-"+self.run_id,"scope":self.scope,"observed_at":turn["observed_at"]}
        return "/api/v1/"+quote(self.context,safe="")+"/facts/batch", {
            "messages":[{"role":"user","content":turn["text"],"ts":turn["observed_at"]}],
            "scopes":[[self.scope]], "session_id":self.run_id,
            "extract":"whole_conversation"}

    def recall(self, check):
        allowed={"id","query","k","valid_as_of","knowledge_as_of","current_markers","prior_markers","provenance_markers","diagnostic"}
        unknown=set(check)-allowed
        if unknown:raise Unsupported("Unknown read fields (including unsupported time axes): "+", ".join(sorted(unknown)))
        valid=check.get("valid_as_of"); known=check.get("knowledge_as_of")
        for value in (valid,known):
            if value is not None:validate_timestamp(value)
        if valid and known:
            raise Unsupported("Combined valid and knowledge time query is not supported by these adapters")
        if self.backend == "brain":
            if known: raise Unsupported("Brain search asOf is valid time; knowledge time requires native entity recordedAt workflow")
            body={"query":check["query"],"userId":self.user,"limit":check.get("k",10)}
            if valid:body["asOf"]=valid
            return "/v1/search",body
        if self.backend == "surreal-agent-memory":
            if valid:raise Unsupported("Official query asOf is knowledge time, not valid time")
            body={"query":check["query"],"k":check.get("k",10),"lens":[[self.scope]]}
            if known:body["asOf"]=known
            return "/api/v1/"+quote(self.context,safe="")+"/query",body
        if valid or known:raise Unsupported("Custom shared-memory recall has no verified temporal filter")
        return "/memory/recall",{"query":check["query"],"scope":self.scope,"limit":check.get("k",10)}

    def call(self, client, path, body):
        start=time.perf_counter()
        try:
            headers={"Authorization":self.token if self.backend=="propria-custom-memory" else "Bearer "+self.token}
            if path.endswith("/facts/batch"):
                import hashlib
                headers["Idempotency-Key"]=self.run_id+"-"+hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
            response=client.post(self.endpoint+path,headers=headers,json=body)
            try:native=response.json()
            except ValueError:native={"raw_text":response.text}
            return {"status":"ok" if response.is_success else "http-error", "http_status":response.status_code,
                    "latency_ms":round((time.perf_counter()-start)*1000,3),"native":native}
        except httpx.HTTPError as exc:
            return {"status":"transport-error","latency_ms":round((time.perf_counter()-start)*1000,3),
                    "error_type":type(exc).__name__}


def execute(adapter, fixture, phase, client):
    validate_fixture(fixture)
    if phase=="prepare" and adapter.backend=="surreal-agent-memory":
        turns=fixture["turns"]
        if not turns:raise ValueError("Prepare requires fixture turns")
        path="/api/v1/"+quote(adapter.context,safe="")+"/facts/batch"
        body={"messages":[{"role":"user","content":turn["text"],"ts":turn["observed_at"]} for turn in turns],
              "scopes":[[adapter.scope]],"session_id":adapter.run_id,"extract":"whole_conversation"}
        result=adapter.call(client,path,body)
        return [{"id":adapter.run_id,"request":{"path":path,"body":body},
                 "source_associations":[{"turn_id":turn["id"],"message_index":i,"source":turn["source"],"observed_at":turn["observed_at"]} for i,turn in enumerate(turns)], **result}]
    entries=fixture["turns"] if phase=="prepare" else fixture["checks"]
    # Preflight the WHOLE batch: unsupported filters never cause partial writes.
    prepared=[]
    for item in entries:
        try:prepared.append((item, (adapter.remember(item) if phase=="prepare" else adapter.recall(item)),None))
        except Unsupported as exc:prepared.append((item,None,str(exc)))
    if phase=="prepare" and any(error for _,_,error in prepared):
        return [{"status":"unsupported","reason":error or "Prepare batch blocked by unsupported sibling", "id":item["id"]} for item,_,error in prepared]
    rows=[]
    for item,request,error in prepared:
        if error:rows.append({"id":item["id"],"status":"unsupported","reason":error});continue
        path,body=request
        result=adapter.call(client,path,body)
        row={"id":item["id"],"request":{"path":path,"body":body},**result}
        if phase=="read" and result["status"]=="ok":
            if adapter.backend=="propria-custom-memory" and isinstance(result["native"],dict) and result["native"].get("available") is False:
                row["status"]="unavailable"
            elif item.get("diagnostic") is True:
                row["checks"]={"status":"unscored", "reason":"Diagnostic only; fixture knowledge clock is not guaranteed"}
            else:row["checks"]=score(result["native"],item)
        rows.append(row)
        if phase=="prepare" and result["status"]!="ok":break
    return rows


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=["prepare","read"])
    parser.add_argument("--backend",choices=BACKENDS,required=True)
    for key in ("endpoint","token-env","scope","run-id","fixture","output"):
        parser.add_argument("--"+key,required=True)
    parser.add_argument("--context");parser.add_argument("--user")
    parser.add_argument("--allow-prepare",action="store_true")
    args=parser.parse_args(argv)
    if args.phase=="prepare" and not args.allow_prepare:parser.error("prepare requires --allow-prepare and an explicitly isolated fixture target")
    output=Path(args.output)
    if output.exists():parser.error("Output already exists; choose a new receipt path")
    fixture=json.loads(Path(args.fixture).read_text(encoding="utf-8"))
    if fixture.get("synthetic_test_data") is not True:parser.error("Only explicitly synthetic fixtures are accepted")
    adapter=Adapter(args.backend,args.endpoint,os.environ.get(args.token_env),context=args.context,user=args.user,scope=args.scope,run_id=args.run_id)
    with httpx.Client(timeout=httpx.Timeout(120,connect=5),follow_redirects=False,trust_env=False) as client:
        results=execute(adapter,fixture,args.phase,client)
    report={"backend":args.backend,"endpoint":args.endpoint,"context":args.context,"user":args.user,"scope":args.scope,
            "run_id":args.run_id,"phase":args.phase,"recorded_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "synthetic_test_data":True,"results":results,
            "capabilities":{"valid_time_query":args.backend=="brain",
                            "knowledge_time_query":args.backend=="surreal-agent-memory",
                            "dedicated_provenance_walk":"unsupported",
                            "scoring":"coarse-native-content-only"}}
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x",encoding="utf-8") as handle:json.dump(report,handle,indent=2,ensure_ascii=False)
    return 0 if all(row["status"]=="ok" for row in results) else 2

if __name__=="__main__":raise SystemExit(main())
