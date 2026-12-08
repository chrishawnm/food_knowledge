"""Regression and SQL/browser parity checks. Run: python3 test_rules.py"""
import datetime
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from build_database import build_database

ROOT = Path(__file__).resolve().parent
NODE = r'''
const fs=require('fs'), vm=require('vm'), assert=require('assert');
const fixtures=JSON.parse(fs.readFileSync(0,'utf8'));
const els=new Map();
const element=id=>{if(!els.has(id))els.set(id,{innerHTML:'',textContent:'',value:'',classList:{toggle(){},add(){},remove(){}},addEventListener(){},setAttribute(){}});return els.get(id)};
const ctx={console,Date,Set,Map,JSON,localStorage:{getItem(){return null},setItem(){},removeItem(){}},document:{getElementById:element,querySelectorAll(){return []}},window:{addEventListener(){}}};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('docs/index.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
let count=0;
for(const t of fixtures){ctx.t=t;const actual=vm.runInContext('FOODS.map(f=>({id:f.id,rule:evaluateFood(t.patient,f).ruleId}))',ctx);
for(const row of actual){assert.equal(row.rule,t.sql[row.id],t.name+': '+row.id);count++;}
assert.equal(actual.find(r=>r.id===t.target).rule,t.expected,t.name);
vm.runInContext(`constSnapshot=schedulerSnapshot(t.patient);`,ctx);
for(const item of ctx.constSnapshot.eligible)assert.equal(item.result.code,'ELIGIBLE_NEW');
for(const item of ctx.constSnapshot.maintained)assert.equal(item.result.code,'MAINTAIN_IN_ROTATION');
assert(!ctx.constSnapshot.eligible.concat(ctx.constSnapshot.maintained).some(x=>x.food.id===t.target) || ['R004','R005'].includes(t.expected),t.name+' excluded target scheduled');
vm.runInContext('state.patients[t.patient.patient_id]=normalizePatient(t.patient);state.selectedPatientId=t.patient.patient_id;renderHistoryTab();renderDecision();renderSchedule();',ctx);
}
vm.runInContext('renderHistoryTab();renderDecision();renderSchedule();',ctx);
console.log(`${fixtures.length} scenarios; ${count} SQL/browser decisions agree; scheduler and render smoke checks passed.`);
'''

def main():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp)/'test.sqlite'
        build_database(db,False)
        c=sqlite3.connect(db); c.row_factory=sqlite3.Row
        fixtures=[]
        cases=[
          ('new fruit','FOOD_APPLE','R005',{}),
          ('tolerated fruit','FOOD_APPLE','R004',{'status':'tolerated_regularly'}),
          ('manual hold','FOOD_APPLE','R010',{'hold':True}),
          ('soy source','FOOD_SOY_YOGURT','R011',{'allergy':'FOOD_SOYBEAN'}),
          ('wheat source','FOOD_FARRO','R011',{'allergy':'FOOD_WHEAT'}),
          ('nut pair','FOOD_PISTACHIO','R013',{'allergy':'FOOD_CASHEW'}),
          ('other nut not paired','FOOD_ALMOND','R017',{'allergy':'FOOD_CASHEW'}),
          ('suspected','FOOD_APPLE','R012',{'allergy':'FOOD_APPLE','verification':'unconfirmed'}),
          ('confirmed before readiness','FOOD_APPLE','R002',{'allergy':'FOOD_APPLE','ready':0}),
          ('FPIES','FOOD_APPLE','R006',{'allergy':'FOOD_APPLE','mechanism':'fpies'}),
          ('reaction status','FOOD_APPLE','R003',{'status':'reaction_reported','ready':0}),
          ('missing readiness','FOOD_APPLE','R014',{'ready':None}),
          ('future birth','FOOD_APPLE','R014',{'dob':'2099-01-01'}),
          ('too young','FOOD_APPLE','R015',{'dob':str(datetime.date.today()-datetime.timedelta(days=30))}),
          ('early planning','FOOD_APPLE','R016',{'dob':str(datetime.date.today()-datetime.timedelta(days=150))}),
          ('missing prep','FOOD_SOY_YOGURT','R018',{}),
          ('unknown eczema','FOOD_ALMOND','R019',{'eczema':'unknown'}),
          ('peanut severe eczema','FOOD_PEANUT','R008',{'eczema':'severe'}),
          ('refuted allergy','FOOD_APPLE','R005',{'allergy':'FOOD_APPLE','verification':'refuted'}),
          ('unknown history','FOOD_APPLE','R009',{'status':'unknown'}),
        ]
        for name,target,expected,opts in cases:
            c.execute('SAVEPOINT test')
            fixture_id='TEST_RULE_FOCAL'
            c.execute("INSERT INTO patient(patient_id,date_of_birth,developmentally_ready,solids_started,currently_ill,eczema_severity,record_source) VALUES(?,?,?,1,0,?,'demo')",(fixture_id,opts.get('dob','2025-01-01'),opts.get('ready',1),opts.get('eczema','none')))
            c.execute("INSERT INTO patient_food_status(patient_id,food_id,status,manual_hold) VALUES(?,?,?,?)",(fixture_id,target,opts.get('status','never_introduced'),int(opts.get('hold',False))))
            if opts.get('allergy'):
                verification=opts.get('verification','confirmed')
                c.execute("INSERT INTO patient_allergy(patient_id,food_id,verification_status,clinician_confirmed,mechanism) VALUES(?,?,?,?,?)",(fixture_id,opts['allergy'],verification,int(verification=='confirmed'),opts.get('mechanism','ige')))
            p=dict(c.execute("SELECT * FROM patient WHERE patient_id=?",(fixture_id,)).fetchone())
            p.update(statuses={target:{'status':opts.get('status','never_introduced')}},allergies=[dict(r) for r in c.execute('SELECT * FROM patient_allergy WHERE patient_id=?',(fixture_id,))],reactions=[],constraints=[],scheduler={'exclusions':[{'food_id':target}] if opts.get('hold') else [],'completions':{}})
            sql={r['food_id']:r['rule_id'] for r in c.execute("SELECT * FROM v_patient_food_decision WHERE patient_id=?",(fixture_id,))}
            assert sql[target]==expected,(name,sql[target],expected)
            fixtures.append(dict(name=name,target=target,expected=expected,patient=p,sql=sql))
            c.execute('ROLLBACK TO test');c.execute('RELEASE test')
        subprocess.run(['node','-e',NODE],input=json.dumps(fixtures),text=True,cwd=ROOT,check=True)

if __name__=='__main__':main()
