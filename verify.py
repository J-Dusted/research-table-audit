"""Check an evidence folder and a final JSON against explicit top-level keys."""
import sys, json, csv, math, hashlib
from pathlib import Path
from collections import defaultdict
from xml.etree import ElementTree

d,final=map(Path,sys.argv[1:3])
a=json.loads((d/'audit.json').read_text(encoding='utf8'))
cfg=json.loads((d/'plan.json').read_text(encoding='utf-8-sig'))
def check(ok, reason):
    if not ok:
        raise ValueError(reason)
check(hashlib.sha256((d/'raw.csv').read_bytes()).hexdigest()==a['sha256'],'raw hash')
groups=defaultdict(list)
ids=set()
with (d/'clean.csv').open(encoding='utf8',newline='') as f:
    for row in csv.DictReader(f):
        i=int(row['__record'])
        check(1<=i<=a['raw_n'] and i not in ids,'lineage')
        ids.add(i)
        groups[row[cfg['group']] if cfg.get('group') else 'all'].append(float(row[cfg['value']]))
check(len(ids)==a['eligible_n'] and groups.keys()==a['groups'].keys(),'cohort')
for g,x in groups.items():
    s=a['groups'][g]
    check(len(x)==s['n'] and math.isclose(math.fsum(x)/len(x),s['mean'],abs_tol=1e-12),g)
ElementTree.parse(d/'distribution.svg')
if (d/'manifest.json').exists():
    manifest=json.loads((d/'manifest.json').read_text(encoding='utf8'))
    for path,h in manifest['files'].items():
        check(hashlib.sha256((d/path).read_bytes()).hexdigest()==h,'changed: '+path)
    with (d/'recount.csv').open(encoding='utf8',newline='') as f:
        rec={row['group']:row for row in csv.DictReader(f)}
    check(rec.keys()==groups.keys(),'SQLite group mismatch')
    for g,s in a['groups'].items():
        check(int(rec[g]['n'])==s['n'],'SQLite n mismatch')
        for col in ('mean','min','max'):
            check(math.isclose(float(rec[g][col]),s[col],abs_tol=1e-10),'SQLite mismatch '+g+' '+col)
    if manifest['steps'].get('infer')==0:
        comp=json.loads((d/'comparison.json').read_text(encoding='utf8'))
        check(comp['case_id']==a['case_id'],'analysis identity')
        with (d/'membership.csv').open(encoding='utf8',newline='') as f:
            m=list(csv.DictReader(f))
        check(len(m)==len(ids) and {int(r['record']) for r in m}==ids,'membership')
        for g,s in comp['used'].items():
            check(sum(int(r['used']) for r in m if r['group']==g)==s['n'],'matched n')
        for pair in comp['pairs']:
            check(0<=pair['p']<=pair['p_holm']<=1,'p adjustment')
            if pair['estimate']=='mean difference':
                diff=comp['used'][pair['comparison']]['mean']-comp['used'][pair['reference']]['mean']
                check(math.isclose(pair['effect'],diff,abs_tol=1e-10),'effect direction')
                check(pair['ci'][0]<=pair['effect']<=pair['ci'][1],'CI')
    print('Checked manifest, SQLite recount and applicable comparison counts.')
def unique(pairs):
    check(len(dict(pairs))==len(pairs),'duplicate JSON key')
    return dict(pairs)
def reject(c):
    raise ValueError(c)
r=json.loads(final.read_text(encoding='utf8'),object_pairs_hook=unique,parse_constant=reject)
check(r['case_id']==a['case_id'],'case_id mismatch')
check(set(sys.argv[3:])<=r.keys(),str(set(sys.argv[3:])-r.keys()))
print('Verified raw hash, IDs, group n/means, SVG syntax, case ID and supplied keys.')
if (d/'failure.json').exists() or a.get('mirror',{}).get('unmatched'):
    print('WARNING: incomplete run or unmatched source records. Explain explicitly.')
