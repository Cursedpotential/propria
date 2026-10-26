from pathlib import Path
b=Path('.local/u01-native-activities-20261026');old=Path('.local/u01-native-association-20261025')
for name in ['run_python.py','audit_source_reads.py','capture_dependencies.py','capture_sources.py']:
 s=(old/name).read_text().replace('native-association','native-activities')
 if name=='capture_sources.py':s=s.replace("'./nativereview'","'./nativeextraction','./profferworker','./nativereview'").replace("['go',","['/home/kasm-user/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64/bin/go',")
 (b/name).write_text(s)
s=(old/'run_fixture.py').read_text().replace('native-association','native-activities')
a=s.index("exists=subprocess.run");z=s.index('net=json.loads')
s=s[:a]+"python=venv+'/bin/python'\n"+s[z:]
s=s.replace("DEV,'go','test'","'-e','GOTOOLCHAIN=local',DEV,'/home/kasm-user/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64/bin/go','test'")
s=s.replace("'./nativereview'","'./nativeextraction','./profferworker','./nativereview'").replace('Test(NativeReviewIsolated|','Test(Native|RegisterAll|PortableTransport|')
(b/'run_fixture.py').write_text(s)
