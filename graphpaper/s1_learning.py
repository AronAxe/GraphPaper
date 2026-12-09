"""Explicit local author feedback and a small held-out preference ranker.

This learns taste from labeled JEV features, not truth or a censorship policy.
No dependency on a training service; no private text is sent anywhere by fitting.
"""
from __future__ import annotations
import json
import math
from .models import now
from .system_one import POLICY_VERSION,fingerprint,number

FEATURES=('craft','novelty','stance_fidelity','reasoning_preserved','voice_fidelity','grounded')
MIN_LABELS=40


def scope(p):
    return ('voice:'+p.voice_profile.library_id if p.voice_profile.library_id else 'project:'+p.id)+':'+p.mode


def initialize(store):
    with store.lock,store.connect() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS s1_feedback(
            id TEXT PRIMARY KEY, scope TEXT NOT NULL, project_id TEXT NOT NULL,
            candidate_id TEXT NOT NULL, label INTEGER NOT NULL, features TEXT NOT NULL,
            correction TEXT NOT NULL, created TEXT NOT NULL, schema TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS s1_feedback_scope ON s1_feedback(scope,created);
            CREATE TABLE IF NOT EXISTS s1_rankers(scope TEXT PRIMARY KEY,data TEXT NOT NULL);
        ''')
        if 'example' not in {r['name'] for r in c.execute('PRAGMA table_info(s1_feedback)')}:
            c.execute("ALTER TABLE s1_feedback ADD COLUMN example TEXT NOT NULL DEFAULT '{}'")


def add_feedback(store,p,candidate_id,label,features,correction='',example=None):
    if type(label) is not int or label not in (0,1):raise ValueError('Feedback is an explicit prefer/reject label.')
    if not isinstance(candidate_id,str) or not candidate_id or len(candidate_id)>200:raise ValueError('Invalid candidate ID.')
    correction=str(correction).strip()
    if len(correction)>2000:raise ValueError('Keep each reusable correction below 2,000 characters.')
    safe={k:float(v) for k,v in features.items() if k in FEATURES and number(v)}
    example={k:str((example or {}).get(k,''))[:limit] for k,limit in (('title',300),('thesis',4000))}
    if not example['title'] and not example['thesis']:example={}
    initialize(store);ident=fingerprint([scope(p),p.id,candidate_id])[:24]
    event={'id':ident,'scope':scope(p),'project_id':p.id,'candidate_id':candidate_id,'label':label,'features':safe,'correction':correction,'created':now(),'schema':POLICY_VERSION,'example':example}
    with store.lock,store.connect() as c:
        previous=c.execute('SELECT * FROM s1_feedback WHERE id=?',(ident,)).fetchone()
        if previous and previous['label']==label and json.loads(previous['features'])==safe and previous['correction']==correction and json.loads(previous['example'])==example and previous['schema']==POLICY_VERSION:
            event['created']=previous['created']
            return event
        c.execute('DELETE FROM s1_rankers WHERE scope=?',(scope(p),))
        c.execute('INSERT OR REPLACE INTO s1_feedback(id,scope,project_id,candidate_id,label,features,correction,created,schema,example) VALUES(?,?,?,?,?,?,?,?,?,?)',(ident,scope(p),p.id,candidate_id,label,json.dumps(safe),correction,event['created'],POLICY_VERSION,json.dumps(example)))
    return event


def record_selection(store,p,candidate_id,features=None,*,historical=False):
    """Record an author choice once; never overwrite explicit ratings or corrections."""
    if p.demo or not isinstance(candidate_id,str) or not candidate_id or len(candidate_id)>200:return False
    initialize(store);ident=fingerprint([scope(p),p.id,candidate_id])[:24]
    marker='s1-selection:'+ident
    with store.lock:
        with store.connect() as c:
            if historical and c.execute('SELECT 1 FROM cache WHERE key=?',(marker,)).fetchone():return False
            c.execute('INSERT OR REPLACE INTO cache VALUES(?,?)',(marker,'true'))
            if c.execute('SELECT 1 FROM s1_feedback WHERE id=?',(ident,)).fetchone():return False
        angle=next((a for a in p.angles if a.id==candidate_id),None)
        add_feedback(store,p,candidate_id,1,{} if historical else (features or {}),example=angle.model_dump() if angle else None)
    return True


def recover_selections(store,p=None):
    """Backfill saved selection events in this scope without inventing old scores."""
    projects=[p]
    if p is None or p.voice_profile.library_id:
        projects=[store.get(row['id']) for row in store.list() if (p is None or row['mode']==p.mode) and not row['demo']]
    added=0
    for previous in projects:
        if previous.demo or (p is not None and scope(previous)!=scope(p)):continue
        for event in previous.feedback:
            if isinstance(event,dict) and event.get('decision')=='selected':
                added+=int(record_selection(store,previous,event.get('angle_id'),historical=True))
    return added


def history(store,p):
    if store is None:return []
    initialize(store)
    with store.connect() as c:rows=c.execute('SELECT * FROM s1_feedback WHERE scope=? ORDER BY created DESC LIMIT 2000',(scope(p),)).fetchall()
    return [{**dict(r),'features':json.loads(r['features']),'example':json.loads(r['example'])} for r in rows]


def guidance(p,store):
    rows=history(store,p);corrections=[];examples=[];size=0
    for r in rows:
        text=r['correction']
        if text and text not in corrections and len(corrections)<5 and size+len(text)<=6000:
            corrections.append(text);size+=len(text)
    for r in rows:
        example=r['example']
        if not example or len(examples)>=4:continue
        item={'choice':'preferred' if r['label'] else 'rejected','title':example.get('title','')[:180],
              'thesis':example.get('thesis','')[:1000],'project_id':r['project_id'],
              'excerpted':len(example.get('title',''))>180 or len(example.get('thesis',''))>1000}
        length=len(json.dumps(item,ensure_ascii=False))
        if size+length<=6000:examples.append(item);size+=length
    if not corrections and not examples:return None
    return {'corrections':corrections,'examples':examples,
            'precedence':'Actual author choices and explicit corrections, not inferred universal style rules and not factual evidence. Use the examples to understand writing preferences, not to copy their topic or claims. The current project instruction wins. These preferences are not a vocabulary filter.'}


def learning_progress(store,p):
    rows=history(store,p)
    qualified=[r for r in rows if r['schema']==POLICY_VERSION and len(r['features'])==len(FEATURES)]
    projects={r['project_id'] for r in qualified};labels={r['label'] for r in qualified}
    return {'choices':len(rows),'corrections':len({r['correction'] for r in rows if r['correction']}),
            'examples':sum(bool(r['example']) for r in rows),'qualified_labels':len(qualified),
            'qualified_projects':len(projects),'required_labels':MIN_LABELS,'required_projects':4,
            'preferred':sum(r['label']==1 for r in qualified),'rejected':sum(r['label']==0 for r in qualified),
            'shared_voice':bool(p.voice_profile.library_id),'ready':len(qualified)>=MIN_LABELS and len(projects)>=4 and len(labels)==2}


def maybe_train(store,p):
    if learning_progress(store,p)['ready'] and model(store,p).get('status')=='not_trained':
        return train(store,p)
    return None


def remove_feedback(store,p,ident):
    initialize(store)
    with store.connect() as c:
        result=c.execute('DELETE FROM s1_feedback WHERE scope=? AND id=?',(scope(p),ident))
        if not result.rowcount:raise KeyError('Feedback not found in this voice/project scope.')
        # A later legacy-event scan must not resurrect deliberately removed feedback.
        c.execute('INSERT OR REPLACE INTO cache VALUES(?,?)',('s1-selection:'+ident,'true'))
        c.execute('DELETE FROM s1_rankers WHERE scope=?',(scope(p),))


def reset_model(store,p):
    initialize(store)
    with store.connect() as c:c.execute('DELETE FROM s1_rankers WHERE scope=?',(scope(p),))


def vector(features):return [features.get(k,.5) for k in FEATURES]


def sigmoid(z):return 1/(1+math.exp(-max(-30,min(30,z))))


def fit(rows):
    weights=[0.]*len(FEATURES);bias=0.
    # Fixed deterministic L2 logistic regression; no random data leakage.
    for _ in range(500):
        grad=[0.]*len(weights);gb=0.
        for r in rows:
            x=vector(r['features']);err=sigmoid(sum(w*v for w,v in zip(weights,x))+bias)-r['label']
            gb+=err
            for i,v in enumerate(x):grad[i]+=err*v
        for i in range(len(weights)):weights[i]-=.35*(grad[i]/len(rows)+.005*weights[i])
        bias-=.35*gb/len(rows)
    return weights,bias


def baseline(features):
    return .6*features.get('craft',.5)+.4*features.get('novelty',.5)


def train(store,p):
    rows=list(reversed([r for r in history(store,p) if r['schema']==POLICY_VERSION and len(r['features'])==len(FEATURES)]))
    projects=list(dict.fromkeys(r['project_id'] for r in rows))
    if len(rows)<MIN_LABELS or len(projects)<4 or len({r['label'] for r in rows})<2:
        return {'status':'insufficient_data','active':False,'labels':len(rows),'projects':len(projects),
            'required_labels':MIN_LABELS,'required_projects':4,'reason':'Use both prefer and reject feedback across at least four projects sharing this voice and mode.'}
    held=set(projects[-max(1,len(projects)//4):]);training=[r for r in rows if r['project_id'] not in held];holdout=[r for r in rows if r['project_id'] in held]
    if len({r['label'] for r in training})<2:
        return {'status':'insufficient_data','active':False,'reason':'Training projects need both preference labels.'}
    w,b=fit(training)
    brier=sum((sigmoid(sum(a*v for a,v in zip(w,vector(r['features'])))+b)-r['label'])**2 for r in holdout)/len(holdout)
    base=sum((baseline(r['features'])-r['label'])**2 for r in holdout)/len(holdout)
    promoted=brier+.01<base
    result={'status':'promoted' if promoted else 'not_better_than_baseline','active':promoted,'features':list(FEATURES),'weights':w,'bias':b,
        'schema':POLICY_VERSION,'trained_at':now(),'labels':len(rows),'train_projects':[g for g in projects if g not in held],
        'holdout_projects':list(held),'holdout_count':len(holdout),'brier':brier,'baseline_brier':base,
        'validation':'held-out projects, not random rows','use':'Bounded preference ranking only. Never overrides authorial/factual constraints.',
        'dataset_hash':fingerprint([(r['id'],r['label'],r['features']) for r in rows])}
    initialize(store)
    with store.connect() as c:c.execute('INSERT OR REPLACE INTO s1_rankers VALUES(?,?)',(scope(p),json.dumps(result)))
    return result


def model(store,p):
    if store is None:return {'active':False,'status':'not_trained'}
    initialize(store)
    with store.connect() as c:r=c.execute('SELECT data FROM s1_rankers WHERE scope=?',(scope(p),)).fetchone()
    return json.loads(r['data']) if r else {'active':False,'status':'not_trained'}


def adjustment(p,store,features):
    if features.get('eligible') is False:return 0.
    m=model(store,p)
    if not m.get('active') or m.get('schema')!=POLICY_VERSION:return 0.
    prediction=sigmoid(sum(w*v for w,v in zip(m['weights'],vector(features)))+m['bias'])
    return max(-.1,min(.1,.2*(prediction-.5)))


def evaluation_export(store,p):
    rows=history(store,p)
    return {'schema':POLICY_VERSION,'scope':scope(p),'created':now(),'feedback':rows,'preference_model':model(store,p),
        'decisions':p.system_one.get('decisions',[]),'evaluation_design':{'compare':['direct writing','graph without JEV','graph with System One'],
        'metrics':['author preference','intent fidelity','unsupported additions','editing minutes','elapsed time','provider cost'],
        'instruction':'Use the same sources, writing model, target and comparable budget. Separate holdout projects. Synthetic transport tests are not evidence of live editorial improvement.'}}
