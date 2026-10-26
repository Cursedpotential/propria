from pathlib import Path
p=Path('.local/u01-native-activities-20261026/make_receipt.py');s=p.read_text();s=s.replace("assert not missing,missing",'''extra_process=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
for row in inputs['files']:
 if row['path'] not in missing:continue
 name=row['path'];extra_process.stdin.write((commit+':'+name+'\\n').encode());extra_process.stdin.flush();header=extra_process.stdout.readline().decode().strip().split();assert len(header)==3,name
 raw=extra_process.stdout.read(int(header[2]));assert extra_process.stdout.read(1)==b'\\n'
 assert hashlib.sha256(raw).hexdigest()==row['sha256'],name
 rows.append({**row,'git_blob':header[0]});pins[name]=row['sha256']
extra_process.stdin.close();extra_process.wait()''')
s=s.replace("'source_before_after_equal':True,", "'source_before_after_equal':True,'before_after_file_count':len(after['files']),'additional_unchanged_runner_inputs_checked_against_git':len(missing),")
s=s.replace("'before-baseline-fix.log']", "'before-baseline-fix.log','before-raw-git.log']")
p.write_text(s)
