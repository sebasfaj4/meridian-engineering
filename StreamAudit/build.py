from app import *
import sqlite3,json,pathlib
db=sqlite3.connect(':memory:')
db.executescript(SCHEMA)
snap=[]
for a in ['Read']+STEPS:
    with db:
        snap.append(process(db,a))
    print(a,snap[-1].get('metrics') or snap[-1].get('tickets'))
p=pathlib.Path
p('demo.html').write_text(p('index.html').read_text().replace('/*DATA*/null',json.dumps(snap)))
