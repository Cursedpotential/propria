# Scratch: create the cutover users on surreal-analysis with the passwords their clients already hold; never prints them.
import base64, json, re, subprocess, urllib.error, urllib.request

users = json.loads(subprocess.run(['ssh', '-o', 'ConnectTimeout=15', '-i', r'C:/Users/matts/.ssh/ovh', 'root@100.91.190.107',
                                   'cat /root/.secrets/surreal-cutover-users.json'], capture_output=True, text=True, check=True).stdout)
d = {}
for line in open(r'C:/Users/matts/.secrets/surreal-analysis-admin.env', encoding='utf-8'):
    m = re.match(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+?)\s*$', line)
    if m:
        d[m.group(1)] = m.group(2).strip('"\'')
http = re.sub(r'^ws', 'http', d['SURREAL_ANALYSIS_URL']).replace('/rpc', '').rstrip('/')
tok = base64.b64encode(f"{d['SURREAL_ANALYSIS_ADMIN_USER']}:{d['SURREAL_ANALYSIS_ADMIN_PASS']}".encode()).decode()


def q(sql, ns=None):
    h = {'Authorization': 'Basic ' + tok, 'Accept': 'application/json'}
    if ns:
        h['surreal-ns'] = ns
    try:
        return [r['status'] for r in json.load(urllib.request.urlopen(
            urllib.request.Request(http + '/sql', data=sql.encode(), method='POST', headers=h), timeout=60))]
    except urllib.error.HTTPError as x:
        return 'HTTP %s %s' % (x.code, x.read()[:200])


def esc(s):
    return s.replace('\\', '\\\\').replace("'", "\\'")


plan = [('root', None, 'ROOT', 'OWNER'), ('propria_admin', None, 'ROOT', 'OWNER'),
        ('brain_caller', 'brain', 'NAMESPACE', 'EDITOR'), ('brain_deployer', 'brain', 'NAMESPACE', 'OWNER')]
for user, ns, level, role in plan:
    print('define', user, q(f"DEFINE USER OVERWRITE {user} ON {level} PASSWORD '{esc(users[user])}' ROLES {role} "
                            f"DURATION FOR TOKEN 1h, FOR SESSION NONE;", ns))
for user, ns, _, _ in plan:
    body = {'user': user, 'pass': users[user]}
    if ns:
        body['ns'] = ns
    try:
        r = urllib.request.urlopen(urllib.request.Request(http + '/signin', data=json.dumps(body).encode(), method='POST',
                                                          headers={'Accept': 'application/json', 'Content-Type': 'application/json'}), timeout=30)
        print('signin', user, r.status)
    except urllib.error.HTTPError as x:
        print('signin', user, 'HTTP', x.code)
