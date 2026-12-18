"""Single query microbenchmark using ephemeral synthetic data."""
import duckdb,platform,os,time,statistics
from pathlib import Path
print(platform.platform(),platform.python_version(),duckdb.__version__)
print(next(l for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')))
print('logical CPUs visible',len(os.sched_getaffinity(0)),Path('/proc/meminfo').read_text().splitlines()[0])
db=duckdb.connect(':memory:',config={'threads':1})
ddl='CREATE TABLE batch AS SELECT i AS ordinal, i%16 AS source_id, (i%7<>0) AS accepted FROM range(100000) t(i)'
sql='SELECT source_id,count(*),countif(accepted) FROM batch GROUP BY source_id ORDER BY source_id'
print('one thread, no indexes, in-memory generated table, first statement followed by five warm calls, OS cache untouched')
print(ddl,sql,sep='\n')
db.execute(ddl)
runs=[]
for _ in range(6):
    t=time.perf_counter_ns()
    rows=db.execute(sql).fetchall()
    runs.append((time.perf_counter_ns()-t)/1e6)
    assert sum(n for _,n,_ in rows)==100000 and sum(n for _,_,n in rows)==85714
print('first ms',runs[0],'warm ms',runs[1:],'warm median ms',statistics.median(runs[1:]))
