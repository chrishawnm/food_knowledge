"""Validate complete demo coverage, SQL/JS parity and scheduler exclusions."""
import json
import datetime as dt
from rule_extensions import GROUPS
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from build_database import build_database
from demo_scenarios import EXPANDED_HISTORIES, install
from test_rules import NODE

ROOT=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    db=Path(tmp)/'demos.sqlite'
    build_database(db,False)
    with sqlite3.connect(db) as c:
        patients,manifest=install(c,ROOT)
        assert {r[0] for r in c.execute('SELECT patient_id FROM patient')}=={f'DEMO_T{i:02}' for i in range(1,32)}
        assert {m['expected_rule'] for m in manifest}=={f'R{i:03}' for i in range(1,20)}
        fixtures=[]
        for p,m in zip(patients,manifest):
            assert len(p['statuses'])==104
            if p['patient_id'] not in ['DEMO_T17','DEMO_T22']:
                assert p['developmentally_ready'] in [0,1]
                assert p['eczema_severity']!='unknown'
            assert p['asthma_or_wheeze'] in [0,1]
            sql=dict(c.execute('SELECT food_id,rule_id FROM v_patient_food_decision WHERE patient_id=?',(p['patient_id'],)))
            assert sql[m['target']]==m['expected_rule'],(m,sql[m['target']])
            expanded=EXPANDED_HISTORIES.get(p['patient_id'][-2:])
            if expanded or p['patient_id'] in ['DEMO_T29','DEMO_T30','DEMO_T31']:
                tolerated={f for f,s in p['statuses'].items() if s['status']=='tolerated_regularly'}
                if expanded:
                    assert tolerated=={'FOOD_'+name for name in expanded.split()}
                else:
                    assert len(tolerated)=={'DEMO_T29':15,'DEMO_T30':30,'DEMO_T31':50}[p['patient_id']]
                active={a['food_id'] for a in p['allergies'] if a['clinical_status']=='active' and a['verification_status'] not in ['refuted','entered_in_error']}
                assert not tolerated & active
                assert not tolerated & {r['food_id'] for r in p['reactions'] if r['clinician_review_status']!='unrelated'}
                assert not tolerated & {e['food_id'] for e in p['scheduler']['exclusions']}
                for fid in active:
                    assert p['statuses'][fid]['status']=='avoided_medical'
                    assert p['statuses'][fid]['frequency_per_week']==0
                    assert not p['statuses'][fid]['last_tolerated_date']
                for fid in tolerated:
                    assert sql[fid]=='R004',(p['patient_id'],fid,sql[fid])
                    diets,related=c.execute('SELECT acceptable_diets_json,cross_reactive_food_ids_json FROM food_knowledge WHERE food_id=?',(fid,)).fetchone()
                    assert not active & set(json.loads(related or '[]'))
                    for g in GROUPS:
                        if fid in g:assert not active & set(g)
                    for d in p['constraints']:
                        if d['active'] and d['required_or_preferred']=='required':assert d['constraint_code'] in json.loads(diets)
                    h=p['statuses'][fid]
                    assert p['date_of_birth']<h['first_exposure_date']<=h['last_tolerated_date']<=str(dt.date.today())
                    assert (dt.date.fromisoformat(h['first_exposure_date'])-dt.date.fromisoformat(p['date_of_birth'])).days>=183
                    assert h['frequency_per_week']>0
                    assert c.execute('SELECT first_exposure_date,last_exposure_date,last_tolerated_date,frequency_per_week FROM patient_food_status WHERE patient_id=? AND food_id=?',(p['patient_id'],fid)).fetchone()==tuple(h[k] for k in ('first_exposure_date','last_exposure_date','last_tolerated_date','frequency_per_week'))
            fixtures.append(dict(name=m['label'],patient=p,sql=sql,target=m['target'],expected=m['expected_rule']))
        actions=r'''
ctx.fixtures=fixtures;
for(const t of fixtures){
  ctx.t=t;
  const plans=vm.runInContext('buildMonthPlan(normalizePatient(t.patient),"2026-12-21").weeks',ctx);
  assert.deepEqual(Array.from(plans,w=>w.weekStart),['2026-12-21','2026-12-28','2027-01-04','2027-01-11']);
  assert.equal(plans[3].days[6].date,'2027-01-17');
  assert(plans.every(w=>w.days.length===7 && w.introductions.length<=2));
  const items=plans.flatMap(w=>w.days.flatMap(d=>d.items));
  for(const item of items)assert.equal(t.sql[item.food.id],item.purpose==='introduction'?'R005':'R004',t.name+': '+item.food.id);
}
vm.runInContext(`
  function demoClone(id){return normalizePatient(JSON.parse(JSON.stringify(fixtures.find(t=>t.patient.patient_id===id).patient)));}
  function expectRule(p,id,r){if(evaluateFood(p,foodById(id)).ruleId!==r)throw Error('Action failed: '+p.patient_id+' '+id+' '+r);}
  const monthPatient=demoClone('DEMO_T01');
  const monthStart='2026-12-21';
  const introItems=w=>w.days.flatMap(d=>d.items).filter(i=>i.purpose==='introduction');
  const baseline=buildMonthPlan(monthPatient,monthStart).weeks;
  const [offered,deferred]=introItems(baseline[0]);
  if(!introItems(baseline[1]).some(i=>i.food.id===offered.food.id))throw Error('Unchecked food did not carry into Week 2');
  monthPatient.scheduler.completions[scheduleItemKey(offered)]=true;
  const refreshed=buildMonthPlan(monthPatient,monthStart).weeks;
  const upcoming=refreshed.slice(1).flatMap(introItems).map(i=>i.food.id);
  if(!upcoming.includes(deferred.food.id)||upcoming.includes(offered.food.id)||new Set(upcoming).size!==upcoming.length)throw Error('Preview carry-forward or deduplication failed');
  if(refreshed.slice(1).some(w=>w.snapshot.maintained.some(i=>i.food.id===offered.food.id)))throw Error('Offered food was inferred tolerated');
  if((refreshed.map(exportWeekTable).join('').match(/<h2>Week /g)||[]).length!==4)throw Error('Month export missing weeks');
  if(!renderWeekPlan(refreshed[1],1).includes('disabled'))throw Error('Preview boxes must be read-only');
  let actionPatient=demoClone('DEMO_T01');
  actionPatient.statuses.FOOD_APPLE.status='tolerated_regularly';expectRule(actionPatient,'FOOD_APPLE','R004');
  actionPatient.statuses.FOOD_APPLE.status='reaction_reported';expectRule(actionPatient,'FOOD_APPLE','R003');
  actionPatient.statuses.FOOD_APPLE.status='unknown';expectRule(actionPatient,'FOOD_APPLE','R009');
  actionPatient=demoClone('DEMO_T12');actionPatient.scheduler.exclusions=[];expectRule(actionPatient,'FOOD_APPLE','R005');
  actionPatient=demoClone('DEMO_T04');actionPatient.currently_ill=0;expectRule(actionPatient,'FOOD_APPLE','R005');
  actionPatient=demoClone('DEMO_T08');actionPatient.constraints[0].required_or_preferred='preferred';expectRule(actionPatient,'FOOD_EGG','R018');
  actionPatient=demoClone('DEMO_T28');actionPatient.constraints[0].required_or_preferred='preferred';expectRule(actionPatient,'FOOD_CHICKEN','R005');
  actionPatient=demoClone('DEMO_T14');actionPatient.allergies[0].verification_status='confirmed';actionPatient.allergies[0].clinician_confirmed=1;expectRule(actionPatient,'FOOD_ALMOND','R002');
  actionPatient.allergies[0].verification_status='refuted';expectRule(actionPatient,'FOOD_ALMOND','R005');
  actionPatient=demoClone('DEMO_T17');actionPatient.developmentally_ready=1;expectRule(actionPatient,'FOOD_APPLE','R005');
  actionPatient=demoClone('DEMO_T22');actionPatient.eczema_severity='none';expectRule(actionPatient,'FOOD_ALMOND','R005');
`,ctx);
const initial=vm.runInContext('createInitialState()',ctx);
assert.equal(Object.keys(initial.patients).length,31);
assert.equal(initial.selectedPatientId,'DEMO_T01');
const retired=['DEMO_P001','DEMO_P002','DEMO_P003','DEMO_P004'];
const savedPatients=Object.fromEntries(retired.map(id=>[id,{patient_id:id,statuses:{}}]));
savedPatients.DEMO_T02={...initial.patients.DEMO_T02,eczema_severity:'moderate'};
ctx.localStorage.getItem=()=>JSON.stringify({version:3,selectedPatientId:retired[0],patients:savedPatients});
const loaded=vm.runInContext('loadState()',ctx);
assert.equal(loaded.selectedPatientId,'DEMO_T01');
assert.equal(loaded.patients.DEMO_T02.eczema_severity,'moderate');
assert(retired.every(id=>loaded.patients[id]));
const picker=vm.runInContext('state=loadState();renderPatientPicker();patientSelect.innerHTML',ctx);
assert.equal((picker.match(/<option /g)||[]).length,31);
assert(retired.every(id=>!picker.includes(id)));
console.log('11 edit transitions, legacy demo hiding, and preservation of saved browser edits passed.');
'''
        subprocess.run(['node','-e',NODE+actions],input=json.dumps(fixtures),text=True,cwd=ROOT,check=True)
        assert not c.execute('PRAGMA foreign_key_check').fetchall()
        print('All 19 rule winners covered; 31 demo profiles validated; all have 104 food statuses. Experienced-eater consistency checks passed.')
