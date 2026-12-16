SCHEMA="""
CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY,root TEXT,priority TEXT,
 owner TEXT,opened INTEGER,due INTEGER,closed INTEGER);
CREATE UNIQUE INDEX IF NOT EXISTS active ON tickets(root) WHERE closed IS NULL;
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,minute INTEGER,action TEXT,
 ticket INTEGER REFERENCES tickets);
CREATE TABLE IF NOT EXISTS timer(minute INTEGER);
INSERT INTO timer SELECT 0 WHERE NOT EXISTS(SELECT 1 FROM timer);
"""
# Dependencies must precede consumers.
GRAPH={'Gateway':[], 'DNS':['Gateway'],'Identity':['DNS'],'Database':['Gateway'],
       'API':['Identity','Database'],'Portal':['API'],'Monitoring':['DNS']}
SKILL=dict(zip(GRAPH,['Network','Network','Security','SQL','Software','Software','Systems']))
TEAM={'Mia':['Network','Security'],'Sam':['Network','Systems','SQL'],
      'Alex':['Software','SQL'],'Lee':['Security','Software','Systems']}
STEPS=['Fail DNS','Fail Database','Advance 20','Recover DNS','Recover Database',
       'Fail Identity','Recover Identity']

def diagnose(faults):
    causes={}
    for node,deps in GRAPH.items():
        # Explicit local health probes distinguish independent faults from cascades.
        causes[node]=sorted(({node} if node in faults else set()).union(*(causes[d] for d in deps)))
    return causes

def process(db,action):
    db.execute('BEGIN IMMEDIATE')
    if action=='Reset':
        db.execute('DELETE FROM history')
        db.execute('DELETE FROM tickets')
        db.execute('UPDATE timer SET minute=0')
    now=db.execute('SELECT minute FROM timer').fetchone()[0]
    active=dict(db.execute('SELECT root,id FROM tickets WHERE closed IS NULL'))
    loads=dict(db.execute('SELECT owner,count(*) FROM tickets WHERE closed IS NULL GROUP BY owner'))
    ticket=None
    if action=='Advance 20':
        now+=20
        db.execute('UPDATE timer SET minute=?',(now,))
    elif action not in ('Reset','Read'):
        verb,_,node=action.partition(' ')
        if node not in GRAPH or verb not in ('Fail','Recover'):
            raise ValueError()
        ticket=active.get(node)
        if verb=='Fail' and not ticket:
            skill=SKILL[node]
            owner=min((t for t in TEAM if skill in TEAM[t]),key=lambda t:(loads.get(t,0),t))
            impact=sum(bool(v) for v in diagnose([node]).values())
            priority,sla=('P1',15) if impact>=3 else ('P2',30) if impact==2 else ('P3',60)
            ticket=db.execute('INSERT INTO tickets(root,priority,owner,opened,due) VALUES(?,?,?,?,?)',
                              (node,priority,owner,now,now+sla)).lastrowid
        elif verb=='Recover' and ticket:
            db.execute('UPDATE tickets SET closed=? WHERE id=?',(now,ticket))
        else:
            action+=' (no change)'
    if action not in ('Read','Reset'):
        db.execute('INSERT INTO history(minute,action,ticket) VALUES(?,?,?)',(now,action,ticket))
    rows=db.execute('SELECT * FROM tickets ORDER BY id DESC').fetchall()
    causes=diagnose([r[1] for r in rows if r[-1] is None])
    return dict(now=now,team=TEAM,graph=GRAPH,skills=SKILL,causes=causes,
                tickets=[list(r)+['Breached' if (now if r[-1] is None else r[-1])>r[-2]
                                   else 'Open' if r[-1] is None else 'Met'] for r in rows],
                log=db.execute('SELECT minute,action,ticket FROM history ORDER BY id DESC LIMIT 30').fetchall())
