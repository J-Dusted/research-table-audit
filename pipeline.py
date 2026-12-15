"""Run the analysis, check its denominator with SQLite, then seal the evidence."""
import csv,sys,sqlite3,subprocess,shutil
from pathlib import Path
from contextlib import closing
from audit import read,dump,digest,table

BASE=Path(__file__).resolve().parent

def execute(script,args):
    return subprocess.run([sys.executable,str(BASE/script),*args],capture_output=True)

def run(plan,d):
    cfg=read(plan)
    if d.exists():
        raise FileExistsError('Choose a new evidence directory')
    audit=execute('audit.py',[plan,d])
    if not d.exists():
        raise RuntimeError(audit.stderr.decode(errors='replace'))
    (d/'audit.log').write_bytes(audit.stdout+audit.stderr)
    steps={'audit':audit.returncode}
    for name in ('pipeline.py','verify.py'):
        shutil.copyfile(BASE/name,d/name)
    if not (d/'audit.json').exists() or not (d/'summary.md').exists():
        raise RuntimeError('Inspect audit.log and failure.json before retrying')
    a=read(d/'audit.json')
    flags=[]
    if audit.returncode:
        flags.append('Audit incomplete: see failure.json. Subsequent steps use CSV only.')
    if a.get('mirror',{}).get('unmatched'):
        flags.append('Resolve multiplicities in diff.csv before pooling sources.')
    if a['events'].get('missing/repeated key'):
        flags.append('Review key conflicts in events.csv before treating rows as independent.')
    sql='SELECT arm,COUNT(*),AVG(y),MIN(y),MAX(y) FROM cohort GROUP BY arm ORDER BY arm'
    (d/'recount.sql').write_text(sql,encoding='utf8')
    with closing(sqlite3.connect(':memory:')) as conn:
        conn.execute('CREATE TABLE cohort (record INTEGER PRIMARY KEY,arm TEXT NOT NULL,y REAL NOT NULL)')
        with (d/'clean.csv').open(encoding='utf8',newline='') as f:
            conn.executemany('INSERT INTO cohort VALUES(?,?,?)',
                ((int(r['__record']),r[cfg['group']] if cfg.get('group') else 'all',float(r[cfg['value']]))
                 for r in csv.DictReader(f)))
        groups=conn.execute(sql).fetchall()
    table(d/'recount.csv',['group','n','mean','min','max'],groups)
    import math
    import csv as csvmod
    # Independently reconcile every original record with the two destinations.
    with (d/'events.csv').open(encoding='utf8',newline='') as stream:
        excluded=[int(r['record']) for r in csvmod.DictReader(stream) if r['rule']=='exclude']
    with (d/'clean.csv').open(encoding='utf8',newline='') as stream:
        kept=[int(r['__record']) for r in csvmod.DictReader(stream)]
    partition=sorted(kept+excluded)==list(range(1,a['raw_n']+1))
    discrepancies=[]
    for arm,n,mean,low,high in groups:
        expected=a['groups'][arm]
        if n!=expected['n'] or not math.isclose(mean,expected['mean'],rel_tol=1e-9,abs_tol=1e-12):
            discrepancies.append(arm)
    mirror=a.get('mirror',{}).get('unmatched',0)
    reconciled=partition and not discrepancies and not mirror and len(groups)==len(a['groups'])
    dump(d/'reconciliation.json',dict(input_rows=a['raw_n'],included=len(kept),excluded=len(excluded),
        partition_complete=partition,sql_disagreements=discrepancies,mirror_unmatched=mirror,
        status='consistent' if reconciled else 'review_required'))
    steps['reconcile']=0 if reconciled else 2
    if not reconciled:
        flags.append('Stop release: resolve record coverage, SQL or raw mirror disagreement. See reconciliation.json.')
    if 'analysis' in cfg and reconciled and not audit.returncode:
        result=execute('infer.py',[d])
        (d/'infer.log').write_bytes(result.stdout+result.stderr)
        steps['infer']=result.returncode
        if result.returncode:
            flags.append('Inference failed: see infer.log. Do not cite partial tests.')
    for key,enabled in [('model','model' in cfg),('plots',cfg.get('plots',False))]:
        if enabled and not any(steps.values()):
            result=execute(key+'.py',[d])
            (d/(key+'.log')).write_bytes(result.stdout+result.stderr)
            steps[key]=result.returncode
            if result.returncode:flags.append('Inspect '+key+'.log before reporting results.')
    lines=[(d/'summary.md').read_text(encoding='utf8'),'## Data checks',
           'Recount from clean.csv via local in-memory SQLite (recount.sql). This checks the cleaned cohort only.',
           f"Input SHA-256 {a['sha256']}",f"Event counts (reasons can overlap) {a['events']}"]
    if 'db' in cfg and not audit.returncode:
        lines.append(f"Read-only source query row counts {a.get('query_rows',{})}")
        if 'mirror' in a:
            lines.append(f"Raw projection differences including multiplicity {a['mirror']}")
    if steps.get('infer')==0:
        lines.extend(['## Comparisons on eligible units',(d/'contrasts.md').read_text(encoding='utf8')])
        comp=read(d/'comparison.json')
        if comp['omitted_after_clean']:
            flags.append('Plot and initial descriptions precede matching. Use comparison.json used for matched inference.')
        if read(d/'warnings.json'):
            flags.append('Review numerical warnings in warnings.json.')
    if steps.get('model')==0:
        lines.append((d/'model.md').read_text(encoding='utf8'))
    if steps.get('plots')==0:
        for fig,rec in read(d/'plots.json')['files'].items():
            if fig.endswith('.png'):
                lines.append(f"![{fig}]({fig})\n\nSource [{rec['data']}]({rec['data']}) · n={rec['n']}")
    lines.extend(['## Review',*flags,*a['review']])
    (d/'report.md').write_text('\n\n'.join(lines),encoding='utf8')
    state=dict(case_id=a['case_id'],status='partial' if any(steps.values()) else 'pending_review',
               steps=steps,review=flags,files={p.name:digest(p) for p in sorted(d.iterdir()) if p.is_file()})
    dump(d/'manifest.json',state)
    check=execute('verify.py',[d,d/'manifest.json','steps','files'])
    if check.returncode:
        state['status']='verification_failed'
        dump(d/'manifest.json',state)
        raise RuntimeError(check.stderr.decode(errors='replace'))
    print(state['status'],flags)
    return 2 if any(steps.values()) else 0

if __name__=='__main__':
    sys.exit(run(*map(Path,sys.argv[1:3])))
