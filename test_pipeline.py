"""Offline integration tests on temporary fixtures."""
from pipeline import run,execute
from audit import read,dump
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as tmp:
    root=Path(tmp)
    plan=root/'plan.json'
    cfg=dict(case_id='demo',csv='demo.csv',value='length',unit='mm',group='batch')
    (root/'demo.csv').write_text('id,batch,length\n1,A,2\n2,A,4\n3,A,5\n2,B,7\n1,B,3\n3,B,\n',encoding='utf8')
    dump(plan,cfg)
    d=root/'basic'
    assert run(plan,d)==0
    assert read(d/'audit.json')['eligible_n']==5
    with (d/'report.md').open('a') as f:
        f.write('altered')
    test=execute('verify.py',[d,d/'manifest.json'])
    assert test.returncode and b'changed: report.md' in test.stderr
    cfg.update(db='absent.db',queries={'mirror':'SELECT batch,length FROM records'})
    dump(plan,cfg)
    d=root/'partial'
    assert run(plan,d)==2
    assert read(d/'manifest.json')['status']=='partial' and (d/'report.md').exists()
    del cfg['db'],cfg['queries']
    cfg['analysis']=dict(order=['A','B'],basis='synthetic paired units',design='paired',id='id',method='mean')
    dump(plan,cfg)
    d=root/'matched'
    assert run(plan,d)==0
    r=read(d/'comparison.json')
    assert r['pairs'][0]['effect']==2 and r['omitted_after_clean']==1
    print('PASS integration: clean recount, tampering, missing DB, paired analysis')
