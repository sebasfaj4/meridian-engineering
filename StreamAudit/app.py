import json
SCHEMA="""
CREATE TABLE IF NOT EXISTS events(source TEXT,id TEXT,minute INTEGER,value INTEGER,
 PRIMARY KEY(source,id));
CREATE TABLE IF NOT EXISTS deliveries(seq INTEGER PRIMARY KEY,raw TEXT,outcome TEXT);
CREATE VIEW IF NOT EXISTS timeline AS
 SELECT source,id,minute,value,
 sum(value) OVER(PARTITION BY source ORDER BY minute,id) running,
 CASE WHEN value>=CASE source WHEN 'Sales' THEN 50000 WHEN 'Support' THEN 60 ELSE 500 END
 THEN 'High' ELSE 'Normal' END flag FROM events;
CREATE VIEW IF NOT EXISTS metrics AS
 SELECT source,count(*) n,sum(value) total,round(avg(value),2) mean,sum(flag='High') alerts
 FROM timeline GROUP BY source;
"""
CONTROL={'Sales':65000,'Support':92,'Telemetry':1000}
def row(source,id,minute,value):
    return dict(source=source,id=id,minute=minute,value=value)

BATCH={'Sales':[row('Sales','S1',1,10000),row('Sales','S3',9,50000)],
       'Support':[row('Support','T1',2,12),row('Support','T2',6,80)],
       'Telemetry':[row('Telemetry','M1',3,100),row('Telemetry','M2',7,900)],
       'Late arrival':[row('Sales','S2',4,5000)]}
BATCH['Dirty batch']=[BATCH['Sales'][0],row('Sales','S1',1,999),
                      row('Support','T3',5,-5),{'source':'Telemetry'}]
STEPS=['Sales','Support','Telemetry','Dirty batch','Late arrival','Replay all']

def insert(db,r):
    if not isinstance(r,dict) or set(r)!={'source','id','minute','value'}:
        return 'Invalid schema'
    s,i,m,v=[r[k] for k in ('source','id','minute','value')]
    if (not isinstance(s,str) or s not in CONTROL or not isinstance(i,str)
        or not i.isascii() or not i.isalnum() or len(i)>20
        or type(m)!=int or not 0<=m<1440 or type(v)!=int or not 0<=v<=10000000):
        return 'Invalid field'
    old=db.execute('SELECT minute,value FROM events WHERE source=? AND id=?',(s,i)).fetchone()
    if old:
        return 'Duplicate' if old==(m,v) else 'Key conflict'
    high=db.execute('SELECT max(minute) FROM events WHERE source=?',(s,)).fetchone()[0]
    db.execute('INSERT INTO events VALUES(?,?,?,?)',(s,i,m,v))
    return 'Late accepted' if high is not None and m<high else 'Accepted'

def process(db,action,records=None):
    db.execute('BEGIN IMMEDIATE')
    source=None
    if action=='Reset':
        db.execute('DELETE FROM deliveries')
        db.execute('DELETE FROM events')
        batch=[]
    elif action=='Read':
        batch=[]
    elif action.startswith('Filter ') and action[7:] in CONTROL:
        source=action[7:]
        batch=[]
    elif action=='Replay all':
        batch=[json.loads(r[0]) for r in db.execute('SELECT raw FROM deliveries ORDER BY seq')]
        db.execute('DELETE FROM events')
        for r in batch:
            insert(db,r)
        batch=[]
    elif action in BATCH:
        batch=BATCH[action]
    elif action=='Import':
        if not isinstance(records,list): raise ValueError()
        batch=records
    else:
        raise ValueError()
    for r in batch:
        outcome=insert(db,r)
        db.execute('INSERT INTO deliveries(raw,outcome) VALUES(?,?)',(json.dumps(r),outcome))
    metrics={s:vals for s,*vals in db.execute('SELECT * FROM metrics')}
    return dict(metrics=[[s,*metrics.get(s,[0,0,0,0]),v] for s,v in CONTROL.items()],
          timeline=db.execute('SELECT * FROM timeline WHERE ? IS NULL OR source=? ORDER BY minute,source,id',
                              (source,source)).fetchall(),
          log=db.execute('SELECT * FROM deliveries ORDER BY seq DESC LIMIT 50').fetchall(),
          counts=dict(db.execute('SELECT outcome,count(*) FROM deliveries GROUP BY outcome')))
