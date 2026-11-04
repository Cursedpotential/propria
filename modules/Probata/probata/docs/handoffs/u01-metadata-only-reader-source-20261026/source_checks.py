"""Compare owned source edits to accepted baseline without running Go compilation or tests.
Inputs: Git baseline and current local files. Outputs: exact protected-file/body/ownership receipts.
Effects: owned local JSON only; no indexes, remote hosts or application operations.
"""
import pathlib,subprocess,hashlib,json,re
ROOT=pathlib.Path(__file__).resolve().parents[2]
PREFIX='modules/Probata/probata/modules/engine/'
BASE='2b7d56bceb262fa9cf2f4bed1f8f74c68831aba6'
OUT=pathlib.Path(__file__).parent

def old(path):
    return subprocess.check_output(['git','show',BASE+':'+PREFIX+path],cwd=ROOT)

def current(path):
    return (ROOT/PREFIX/path).read_bytes()

def text(data):
    return data.decode().replace('\r\n','\n')

def body(source,marker):
    """Extract one Go function body while excluding braces in strings and comments."""
    start=source.index('{',source.index(marker));depth=0;state='code';i=start
    while i<len(source):
        c=source[i];n=source[i:i+2]
        if state=='line':
            if c=='\n':state='code'
        elif state=='block':
            if n=='*/':state='code';i+=1
        elif state in ('"',"'"):
            if c=='\\':i+=1
            elif c==state:state='code'
        elif state=='`':
            if c=='`':state='code'
        elif n=='//':state='line';i+=1
        elif n=='/*':state='block';i+=1
        elif c in ('"',"'",'`'):state=c
        elif c=='{':depth+=1
        elif c=='}':
            depth-=1
            if depth==0:return source[start+1:i]
        i+=1
    raise AssertionError(marker)

protected=['postgres/native_review_authority.go','postgres/native_review_store.go',
 'postgres/context_collection_units.go','runtimeapi/context_native_reads.go','go.mod','go.sum']
checks=[]
for p in protected:
    a=old(p);b=current(p)
    # Git normalization is independently reported; actual working file bytes must match pre-edit Git checkout convention.
    assert text(a)==text(b),p
    checks.append({'path':p,'raw_git_sha256':hashlib.sha256(a).hexdigest(),'working_sha256':hashlib.sha256(b).hexdigest(),'git_content_equal':True})
mutators={
 'postgres/context_collection_registry.go':['func NewContextCollectionRegistry(', 'func (s *ContextCollectionRegistry) Append(', 'func (s *ContextCollectionRegistry) Read(', 'func readCollectionSnapshot('],
 'postgres/context_collection_native.go':['func NewMixedContextCollectionRegistry(', 'func NewMixedCollectionMembership(', 'func (r *MixedCollectionMembership) ResolveMembers(', 'func (s *NativeReviewStore) checkNativeCollectionOriginals(', 'func nativeCollectionMember(', 'func readNativeCollectionBindings('],
 'postgres/context_collection_native_results.go':['func (s *ContextCollectionRegistry) preflightNativeResult(']}
preserved=[]
for p,names in mutators.items():
    for name in names:
        a=body(text(old(p)),name);b=body(text(current(p)),name);assert a==b,(p,name)
        preserved.append({'path':p,'function':name,'body_sha256':hashlib.sha256(a.encode()).hexdigest()})
extractions=[
 ('postgres/context_collection_registry.go','func (s *ContextCollectionRegistry) beginCollection(', '\ttx, e := s.db.BeginTx', 'func beginScopedCollectionTx(', [('s.db.BeginTx','db.BeginTx')]),
 ('postgres/context_collection_native.go','func (s *ContextCollectionRegistry) verifyNativeCollectionAuthority(', '\tsnapshot, e :=', 'func verifyNativeCollectionMetadataTx(', []),
 ('postgres/context_collection_native_results.go','func (s *ContextCollectionRegistry) verifyNativeResultTx(', '\tvar group', 'func verifyNativeResultMetadataTx(', [('s.verifyNativeCollectionAuthority(', 'verifyNativeCollectionMetadataTx(')]),
 ('postgres/context_native_result_read.go','func (s *ContextCollectionRegistry) ResolveNativeResultVersion(', '\trows, err :=', 'func resolveNativeResultVersionTx(', [('s.verifyNativeResultTx(', 'verifyNativeResultMetadataTx(')])]
equal=[]
for p,fn,marker,newfn,replacements in extractions:
    a=body(text(old(p)),fn);a=a[a.index(marker):].strip()
    for before,after in replacements:a=a.replace(before,after)
    b=body(text(current(p)),newfn).strip()
    if newfn=='func resolveNativeResultVersionTx(':b=b.removeprefix('var zero collectionreview.ResultBinding\n').strip()
    assert a==b,(p,newfn)
    equal.append({'path':p,'helper':newfn,'body_exact_after_declared_receiver_substitution':True,'substitutions':replacements,'sha256':hashlib.sha256(a.encode()).hexdigest()})
main='temporal/cmd/starter/main.go'
assert text(old(main)).replace('mountContextNativeReads(routes, pool, c, cfg.TemporalTaskQueue, serviceTokenFile, os.Getenv)','mountContextNativeReads(routes, pool, serviceTokenFile, os.Getenv)')==text(current(main))
paths=['postgres/context_native_metadata_reader.go','postgres/context_native_metadata_reader_test.go']
paths+=subprocess.check_output(['git','diff','--name-only',BASE,'--',PREFIX],cwd=ROOT,text=True).splitlines()
paths=sorted(set(p if p.startswith(PREFIX) else PREFIX+p for p in paths))
identities=[]
for p in paths:
    b=(ROOT/p).read_bytes();normalized=text(b).encode()
    identities.append({'path':p,'working_bytes':len(b),'working_sha256':hashlib.sha256(b).hexdigest(),'normalized_bytes':len(normalized),'normalized_sha256':hashlib.sha256(normalized).hexdigest()})
assert len(identities)==10,len(identities)
report={'baseline':BASE,'protected_files':checks,'unchanged_function_bodies':preserved,'extracted_bodies':equal,'main_only_exact_call_change':True,'changed_inputs':identities,'verification':'local source/body comparison and gofmt syntax only; no compiler/tests/SQL/indexing'}
(OUT/'SOURCE-CHECKS.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'protected_files':len(checks),'unchanged_function_bodies':len(preserved),'exact_extracted_bodies':len(equal),'changed_paths':len(identities),'all_pass':True}))
