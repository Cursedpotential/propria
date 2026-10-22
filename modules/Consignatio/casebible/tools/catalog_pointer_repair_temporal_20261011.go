// CatalogPointerRepair executes one metadata-only repair using separately tracked Temporal Activities.
// Inputs: immutable server job and manifest hash. Outputs: receipts. No source objects are mutated.
// Byline: Codex GPT-6, 2026-10-11; sibling of RestorationZeroCatalog.
package main

import (
 "context"
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "fmt"
 "os"
 "os/exec"
 "path/filepath"
 "time"
 "go.temporal.io/sdk/activity"
 "go.temporal.io/sdk/client"
 "go.temporal.io/sdk/temporal"
 "go.temporal.io/sdk/worker"
 "go.temporal.io/sdk/workflow"
)

type Step struct { Stage string; Table string }
type Plan struct { Work string; ManifestSHA256 string; Steps []Step }
type StageReceipt struct { Stage string; Table string; Receipt string; SHA256 string }

// repair sequences validation, per-table history restores, inventory, aliases, views and independent readback.
// Inputs: pinned plan. Outputs: bounded receipt references. Effects: only allowlisted metadata Activities.
func repair(ctx workflow.Context, plan Plan) ([]StageReceipt,error) {
 result:=[]StageReceipt{}
 for _,step:=range plan.Steps {
  id:=step.Stage; if step.Table!="" {id+="-"+step.Table}
  opts:=workflow.ActivityOptions{ActivityID:id,StartToCloseTimeout:25*time.Minute,HeartbeatTimeout:time.Minute,RetryPolicy:&temporal.RetryPolicy{MaximumAttempts:1}}
  var r StageReceipt
  if err:=workflow.ExecuteActivity(workflow.WithActivityOptions(ctx,opts),"CatalogPointerRepairStage",plan.Work,plan.ManifestSHA256,step).Get(ctx,&r);err!=nil{return result,err}
  result=append(result,r)
 }
 return result,nil
}

// stage executes one fixed Python metadata operation and retains Activity identity and exact receipt bytes.
// Inputs: job/hash and allowlisted step. Outputs: receipt/hash. Effects: scoped catalog and receipt writes only.
func stage(ctx context.Context, work, manifestHash string, step Step) (StageReceipt,error) {
 var empty StageReceipt
 if filepath.Clean(work)!="/data/probata/volumes/catalog-recovery-20261008/catalog-pointer-repair-20261011-v6" {return empty,fmt.Errorf("unexpected job path")}
 raw,err:=os.ReadFile(filepath.Join(work,"job-manifest.json"));if err!=nil{return empty,err}
 h:=sha256.Sum256(raw);if hex.EncodeToString(h[:])!=manifestHash{return empty,fmt.Errorf("job manifest changed")}
 allowed:=map[string]bool{"source_occurrences":true,"vault_index_source_20260918":true,"vault_occ_v1":true,"md5_sha1_bridge_20261002":true,"bucket_objects":true,"bucket_listing_receipts":true,"corrupt_recovery":true,"integrity_hold":true,"recovery_integrity_20260916":true,"export_unit_members_v1":true}
 switch step.Stage {
 case "restore":if !allowed[step.Table]{return empty,fmt.Errorf("table not allowlisted")}
 case "validate","inventory","aliases","views","readback":if step.Table!=""{return empty,fmt.Errorf("unexpected table")}
 default:return empty,fmt.Errorf("unknown stage")
 }
 name:=step.Stage;if step.Table!=""{name+="-"+step.Table}
 log,err:=os.OpenFile(filepath.Join(work,name+".activity.log"),os.O_CREATE|os.O_APPEND|os.O_WRONLY,0600);if err!=nil{return empty,err};defer log.Close()
 info:=activity.GetInfo(ctx);fmt.Fprintf(log,"workflow=%s run=%s activity=%s attempt=%d\n",info.WorkflowExecution.ID,info.WorkflowExecution.RunID,info.ActivityID,info.Attempt)
 args:=[]string{"-B",filepath.Join(work,"catalog_pointer_repair_20261011.py"),step.Stage,"--work",work};if step.Table!=""{args=append(args,"--table",step.Table)}
 cmd:=exec.CommandContext(ctx,"python3",args...);cmd.Env=append(os.Environ(),"PYTHONDONTWRITEBYTECODE=1");cmd.Stdout=log;cmd.Stderr=log
 done:=make(chan struct{});defer close(done);activity.RecordHeartbeat(ctx,name)
 go func(){t:=time.NewTicker(15*time.Second);defer t.Stop();for {select {case <-done:return;case <-t.C:activity.RecordHeartbeat(ctx,name)}}}()
 if err:=cmd.Run();err!=nil{return empty,fmt.Errorf("%s failed; retained log %s: %w",name,log.Name(),err)}
 receipt:=filepath.Join(work,name+".receipt.json");b,err:=os.ReadFile(receipt);if err!=nil{return empty,err};sum:=sha256.Sum256(b)
 return StageReceipt{step.Stage,step.Table,receipt,hex.EncodeToString(sum[:])},nil
}

// main hosts one bounded worker and records the actual terminal Temporal history.
// Inputs: job path, manifest hash, existing Temporal endpoint. Outputs: terminal receipt. Effects: temporary worker.
func main(){
 if len(os.Args)!=4 {panic("usage: runner job manifest-sha256 temporal-endpoint")}
 plan:=Plan{Work:os.Args[1],ManifestSHA256:os.Args[2]}
 b,err:=os.ReadFile(filepath.Join(plan.Work,"config.json"));if err!=nil{panic(err)}
 var cfg map[string]json.RawMessage;if err=json.Unmarshal(b,&cfg);err!=nil{panic(err)}
 var repairID string;var tables []map[string]json.RawMessage
 if err=json.Unmarshal(cfg["repair_id"],&repairID);err!=nil{panic(err)}
 if err=json.Unmarshal(cfg["tables"],&tables);err!=nil{panic(err)}
 plan.Steps=append(plan.Steps,Step{Stage:"validate"})
 if _,resuming:=cfg["resume_from"];!resuming {
 for _,t:=range tables {var target string;if err=json.Unmarshal(t["target"],&target);err!=nil{panic(err)};plan.Steps=append(plan.Steps,Step{Stage:"restore",Table:target})}
}
 if _,reusedInventory:=cfg["resume_after_inventory"];!reusedInventory {plan.Steps=append(plan.Steps,Step{Stage:"inventory"})}
 for _,s:=range []string{"aliases","views","readback"}{plan.Steps=append(plan.Steps,Step{Stage:s})}
 c,err:=client.Dial(client.Options{HostPort:os.Args[3]});if err!=nil{panic(err)};defer c.Close()
 queue:="catalog-pointer-repair-20261011";w:=worker.New(c,queue,worker.Options{MaxConcurrentActivityExecutionSize:1})
 w.RegisterWorkflowWithOptions(repair,workflow.RegisterOptions{Name:"CatalogPointerRepair"});w.RegisterActivityWithOptions(stage,activity.RegisterOptions{Name:"CatalogPointerRepairStage"})
 if err=w.Start();err!=nil{panic(err)};defer w.Stop()
 run,err:=c.ExecuteWorkflow(context.Background(),client.StartWorkflowOptions{ID:repairID,TaskQueue:queue},"CatalogPointerRepair",plan);if err!=nil{panic(err)}
 fmt.Println("workflow",run.GetID(),"run",run.GetRunID())
 var results []StageReceipt;runErr:=run.Get(context.Background(),&results)
 events:=map[string]int{};it:=c.GetWorkflowHistory(context.Background(),run.GetID(),run.GetRunID(),false,0)
 for it.HasNext(){e,err:=it.Next();if err!=nil{panic(err)};events[e.EventType.String()]++}
 receipt:=map[string]any{"workflow_id":run.GetID(),"run_id":run.GetRunID(),"completed":runErr==nil,"events":events,"results":results,"no_source_object_writes":true,"go_orchestrated":true,"python_orchestration":false}
 if runErr!=nil{receipt["error"]=runErr.Error()}
 data,err:=json.MarshalIndent(receipt,"","  ");if err!=nil{panic(err)}
 f,err:=os.OpenFile(filepath.Join(plan.Work,"temporal-receipt.json"),os.O_CREATE|os.O_EXCL|os.O_WRONLY,0600);if err!=nil{panic(err)}
 if _,err=f.Write(data);err!=nil{panic(err)};f.Close()
 fmt.Println(string(data));if runErr!=nil{os.Exit(1)}
}
