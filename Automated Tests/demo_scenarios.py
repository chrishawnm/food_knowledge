"""One source for complete fictional UI/SQLite demo scenarios and their guide."""
import datetime as dt
import json
from rule_extensions import GROUPS

# ID suffix, label, focal food, expected rule, scenario changes.
CASES = [
 ('01','Ready: new foods and rotation','FOOD_APPLE','R005',{}),
 ('02','Regularly tolerated foods','FOOD_EGG','R004',{'status':'tolerated_regularly'}),
 ('03','Not developmentally ready','FOOD_APPLE','R001',{'ready':0}),
 ('04','Currently ill','FOOD_APPLE','R001',{'ill':1}),
 ('05','Confirmed peanut allergy','FOOD_PEANUT','R002',{'allergy':'FOOD_PEANUT'}),
 ('06','Confirmed milk FPIES','FOOD_COW_MILK','R006',{'allergy':'FOOD_COW_MILK','mechanism':'fpies'}),
 ('07','Reported egg reaction','FOOD_EGG','R003',{'status':'reaction_reported','reaction':True}),
 ('08','Required vegan diet','FOOD_EGG','R007',{'diet':'vegan'}),
 ('09','Required gluten-free diet','FOOD_WHEAT','R007',{'diet':'gluten_free'}),
 ('10','Peanut: severe eczema pathway','FOOD_PEANUT','R008',{'eczema':'severe'}),
 ('11','Required halal: certification missing','FOOD_APPLE','R009',{'diet':'halal'}),
 ('12','Explicit apple hold','FOOD_APPLE','R010',{'hold':True}),
 ('13','Tofu allergy: soy yogurt review','FOOD_SOY_YOGURT','R011',{'allergy':'FOOD_SOYBEAN'}),
 ('14','Unconfirmed almond allergy','FOOD_ALMOND','R012',{'allergy':'FOOD_ALMOND','verification':'unconfirmed'}),
 ('15','Cashew allergy: pistachio review','FOOD_PISTACHIO','R013',{'allergy':'FOOD_CASHEW'}),
 ('16','Walnut allergy: pecan review','FOOD_PECAN','R013',{'allergy':'FOOD_WALNUT'}),
 ('17','NEGATIVE TEST: unanswered readiness','FOOD_APPLE','R014',{'ready':None}),
 ('18','Three months: too early','FOOD_APPLE','R015',{'days_old':90,'ready':0,'solids':0}),
 ('19','Five months: early planning','FOOD_APPLE','R016',{'days_old':150}),
 ('20','Moderate eczema: new allergen review','FOOD_ALMOND','R017',{'eczema':'moderate'}),
 ('21','Soy yogurt: preparation evidence missing','FOOD_SOY_YOGURT','R018',{}),
 ('22','NEGATIVE TEST: unanswered eczema','FOOD_ALMOND','R019',{'eczema':'unknown'}),
 ('23','Food-history alternatives','FOOD_APPLE','R009',{'status':'previously_tolerated_not_recent'}),
 ('24','Refuted allergy does not exclude','FOOD_APPLE','R005',{'allergy':'FOOD_APPLE','verification':'refuted'}),
 ('25','Preferred vegan is not a restriction','FOOD_CHICKEN','R005',{'diet':'vegan','preferred':True}),
 ('26','Confirmed allergy beats not-ready','FOOD_PEANUT','R002',{'allergy':'FOOD_PEANUT','ready':0}),
 ('27','Required kosher: certification missing','FOOD_APPLE','R009',{'diet':'kosher'}),
 ('28','Required vegetarian diet','FOOD_CHICKEN','R007',{'diet':'vegetarian'}),
 ('29','Experienced eater: 15 tolerated foods','FOOD_APPLE','R004',{'tolerated_count':15,'days_old':270}),
 ('30','Experienced eater: 30 tolerated; peanut allergy','FOOD_PEANUT','R002',{'tolerated_count':30,'days_old':360,'allergy':'FOOD_PEANUT'}),
 ('31','Experienced eater: 50 tolerated; vegan; cashew allergy','FOOD_CASHEW','R002',{'tolerated_count':50,'days_old':450,'allergy':'FOOD_CASHEW','diet':'vegan'}),
]

# Curated histories for selected eight-month fixtures. Keep focal foods out of
# these lists so a more varied history cannot change the case's expected rule.
EXPANDED_HISTORIES = {
    '01': 'OAT BANANA CARROT BROCCOLI LENTIL CHICKEN SWEET_POTATO AVOCADO',
    '05': 'OAT BANANA APPLE CHICKEN EGG CARROT LENTIL AVOCADO SWEET_POTATO',
    '06': 'OAT RICE BANANA APPLE LENTIL CARROT BROCCOLI SWEET_POTATO CHICKEN EGG',
    '07': 'OAT BANANA APPLE CHICKEN RICE CARROT LENTIL BROCCOLI AVOCADO',
    '08': 'OAT BANANA APPLE LENTIL CARROT BROCCOLI SWEET_POTATO AVOCADO',
    '09': 'RICE QUINOA BANANA APPLE EGG CHICKEN CARROT LENTIL SWEET_POTATO',
    '12': 'OAT BANANA BROCCOLI CHICKEN EGG CARROT LENTIL SWEET_POTATO',
    '13': 'OAT BANANA APPLE RICE CARROT LENTIL BROCCOLI CHICKEN EGG',
    '15': 'OAT BANANA APPLE RICE CARROT LENTIL BROCCOLI SWEET_POTATO CHICKEN EGG',
    '28': 'OAT BANANA APPLE RICE EGG CARROT LENTIL BROCCOLI SWEET_POTATO',
}

def install(connection, project):
    today=dt.date.today()
    foods=[r[0] for r in connection.execute('SELECT food_id FROM food_knowledge ORDER BY food_id')]
    food_info={r[0]:dict(name=r[1],diets=json.loads(r[2] or '[]'),related=json.loads(r[3] or '[]'),prep=r[4],major=r[5],type=r[6]) for r in connection.execute('SELECT food_id,food_name,acceptable_diets_json,cross_reactive_food_ids_json,preparation_source_url,is_fda_major_allergen,food_type FROM food_knowledge')}
    patients=[]; manifest=[]
    for suffix,label,target,rule,opt in CASES:
        pid='DEMO_T'+suffix
        birth=today-dt.timedelta(days=opt.get('days_old',240))
        p=dict(patient_id=pid,date_of_birth=str(birth),gestational_age_weeks=40,
          corrected_age_months=None,country_code='US',solids_started=opt.get('solids',1),
          developmentally_ready=opt.get('ready',1),texture_level='puree' if opt.get('solids',1) else 'none',
          currently_ill=opt.get('ill',0),eczema_severity=opt.get('eczema','none'),asthma_or_wheeze=0,record_source='demo')
        # Only append missing IDs: never overwrite patient/browser edits on reinstallation.
        exists=connection.execute('SELECT 1 FROM patient WHERE patient_id=?',(pid,)).fetchone()
        if not exists:
            connection.execute('INSERT INTO patient ('+','.join(p)+') VALUES ('+','.join('?' for _ in p)+')',list(p.values()))
        p.update(demo_label=label,allergies=[],reactions=[],constraints=[],statuses={},scheduler={'exclusions':[],'completions':{}})
        experienced=bool(opt.get('tolerated_count'))
        expanded=['FOOD_'+name for name in EXPANDED_HISTORIES.get(suffix,'').split()]
        assert set(expanded)<=set(foods) and len(expanded)==len(set(expanded)) and target not in expanded
        tolerance=list(expanded)
        if experienced:
            # Explicit exclusion checks BEFORE selecting any tolerated history.
            concern={opt['allergy']} if opt.get('allergy') else set()
            blocked=set(concern)
            for fid in concern:
                blocked.update(food_info[fid]['related'])
                for group in GROUPS:
                    if fid in group:blocked.update(group)
            blocked.update(['FOOD_MANGO','FOOD_PEAR'])  # reserved for historical/preference examples
            preferred=['FOOD_APPLE','FOOD_BANANA','FOOD_OAT','FOOD_RICE','FOOD_AVOCADO','FOOD_SWEET_POTATO','FOOD_BROCCOLI','FOOD_CARROT','FOOD_LENTIL','FOOD_WHEAT','FOOD_SESAME','FOOD_PEANUT','FOOD_SALMON','FOOD_CHICKEN','FOOD_BLUEBERRY']
            for fid in dict.fromkeys(preferred+foods):
                f=food_info[fid]
                if fid in blocked or not f['prep'] or f['type']=='fat':continue
                if opt.get('diet') and opt['diet'] not in f['diets']:continue
                tolerance.append(fid)
                if len(tolerance)==opt['tolerated_count']:break
            assert len(tolerance)==opt['tolerated_count']
            p['texture_level']='mixed'
            if not exists:connection.execute('UPDATE patient SET texture_level=? WHERE patient_id=?',('mixed',pid))
        for fid in foods:
            status=opt.get('status','never_introduced') if fid==target else 'never_introduced'
            if suffix=='01' and fid in ['FOOD_OAT','FOOD_BANANA']:status='tolerated_regularly'
            if suffix=='23':
                status={'FOOD_APPLE':'previously_tolerated_not_recent','FOOD_BANANA':'avoided_preference','FOOD_CARROT':'avoided_medical','FOOD_PEANUT':'unknown'}.get(fid,status)
            if opt.get('allergy')==fid and opt.get('verification','confirmed')!='refuted':status='avoided_medical' if fid!=target else status
            if expanded:
                if fid in expanded:status='tolerated_regularly'
                elif opt.get('allergy')==fid:status='avoided_medical'
            if experienced:
                if fid in tolerance:status='tolerated_regularly'
                elif fid==opt.get('allergy'):status='avoided_medical'
                elif fid=='FOOD_MANGO':status='previously_tolerated_not_recent'
                elif fid=='FOOD_PEAR':status='avoided_preference'
            tolerated=status=='tolerated_regularly'
            last=str(today-dt.timedelta(days=1)) if tolerated else ''
            frequency=3 if tolerated else 0
            first=None
            if experienced and tolerated:
                n=tolerance.index(fid)
                first=str(today-dt.timedelta(days=(len(tolerance)-n)*3+30))
                last=str(today-dt.timedelta(days=1+n%(3 if food_info[fid]['major'] else 14)))
                frequency=2 if food_info[fid]['major'] else 1
            elif experienced and fid=='FOOD_MANGO':
                first=str(today-dt.timedelta(days=65));last=str(today-dt.timedelta(days=45))
            elif expanded and tolerated:
                n=expanded.index(fid)
                first=str(birth+dt.timedelta(days=190+4*n))
                last=str(today-dt.timedelta(days=1+n%7))
                frequency=2 if food_info[fid]['major'] else 1+n%3
            p['statuses'][fid]=dict(status=status,last_exposure_date=last,last_tolerated_date=last,frequency_per_week=frequency)
            if first:p['statuses'][fid]['first_exposure_date']=first
            if not exists:
                connection.execute('INSERT INTO patient_food_status(patient_id,food_id,status,last_exposure_date,last_tolerated_date,frequency_per_week,manual_hold,source_type,evidence_note) VALUES(?,?,?,?,?,?,?,\'demo\',\'Fictional scenario; not a feeding prescription.\')',
                    (pid,fid,status,last or None,last or None,frequency,int(bool(opt.get('hold') and fid==target))))
                if first:connection.execute('UPDATE patient_food_status SET first_exposure_date=? WHERE patient_id=? AND food_id=?',(first,pid,fid))
        if opt.get('allergy'):
            v=opt.get('verification','confirmed')
            a=dict(food_id=opt['allergy'],clinical_status='active',verification_status=v,mechanism=opt.get('mechanism','ige'),clinician_confirmed=int(v=='confirmed'),notes='Fictional testing record only.')
            p['allergies'].append(a)
            if not exists:
                connection.execute('INSERT INTO patient_allergy(patient_id,'+','.join(a)+',source_type) VALUES('+','.join('?' for _ in range(len(a)+1))+",'demo')",[pid,*a.values()])
        if opt.get('reaction'):
            r=dict(food_id=target,occurred_at=str(today-dt.timedelta(days=7))+'T10:00:00',clinician_review_status='unreviewed',time_to_onset_minutes=20,severity='mild',food_form='Fictional cooked egg',skin_symptoms_json='["hives"]',epinephrine_given=0,emergency_visit=0,hospitalization=0,reported_by='demo',notes='Fictional event only.')
            p['reactions'].append(r)
            if not exists:connection.execute('INSERT INTO reaction_event(patient_id,'+','.join(r)+') VALUES('+','.join('?' for _ in range(len(r)+1))+')',[pid,*r.values()])
        if opt.get('diet'):
            d=dict(constraint_code=opt['diet'],reason_code='religious' if opt['diet'] in ['halal','kosher'] else 'family_preference',required_or_preferred='preferred' if opt.get('preferred') else 'required',certification_required=int(opt['diet'] in ['halal','kosher']),active=1)
            p['constraints'].append(d)
            if not exists:connection.execute('INSERT INTO dietary_constraint(patient_id,'+','.join(d)+',source_type) VALUES('+','.join('?' for _ in range(len(d)+1))+",'demo')",[pid,*d.values()])
        if opt.get('hold'):p['scheduler']['exclusions']=[dict(food_id=target,reason='temporary_hold',notes='Fictional explicit hold for testing.')]
        patients.append(p)
        manifest.append(dict(patient_id=pid,label=label,target=target,expected_rule=rule,tolerated_count=len(tolerance) if experienced else sum(s['status']=='tolerated_regularly' for s in p['statuses'].values())))
    html=project/'docs/index.html'; content=html.read_text()
    start='    // GENERATED DEMOS START'; end='    // GENERATED DEMOS END'
    block=start+'\n    DEMO_PATIENTS.push(...'+json.dumps(patients)+');\n'+end
    if start in content:
        before,rest=content.split(start,1); _,after=rest.split(end,1);content=before+block+after
    else:content=content.replace('    const defaultFoodStatus',block+'\n\n    const defaultFoodStatus',1)
    html.write_text(content)
    (project/'demo_expectations.json').write_text(json.dumps(dict(generated_date=str(today),scenarios=manifest),indent=2)+'\n')
    header='''# Demo patient guide

All 31 demo patients are fictional. The scenarios have every engine-relevant profile
field answered and all 104 food histories explicitly populated, except the two
clearly labeled negative tests. Those intentionally leave exactly one profile
answer unknown to exercise R014/R019. T23 intentionally includes unknown food
history; that is different from an incomplete demographic/readiness profile.

All new patients are term infants; corrected age is NULL because it is not
applicable. Empty allergy/reaction/diet lists mean none recorded in the fictional
scenario, not proof of absence. No invented clinician identity or real patient
information is used. Most foods default to never_introduced **only in these test
fixtures**, not as a production assumption. Regularly tolerated foods have recent
dates and a fictional weekly frequency; these are not recommended feeding doses.

## How to use

1. Replace GitHub Pages index.html with docs/index.html from this package.
2. Select a DEMO_T patient in the dropdown; the scenario name appears beside it.
3. Inspect Patient Data, then find the focal food in Food Decision.
4. Compare the rule ID below, then inspect Weekly Schedule. Held/excluded/review
   foods must not be scheduled. Some other foods may independently need review.
5. Change one field at a time and revisit Food Decision/Weekly Schedule.

New IDs are added to existing browser storage without overwriting edits. Older
legacy profiles are hidden from the picker; their saved records are not deleted.
Reset Demo restores all fixtures but discards your browser edits; export first if
needed. Existing SQLite rows are also preserved when adding missing demo IDs.

## Expected focal decisions

Generated on DATE. Ages are relative to that generation date: normally about
eight months, T18 about three months, and T19 about five months. The live engine
uses today's date, so age-specific expected outputs change as fixtures age.
Rebuilding generates fresh dates; it does not refresh already saved browser rows.

| Patient | Scenario | Focal food ID | Expected rule |
|---|---|---|---|
'''.replace('DATE',str(today))
    rows='\n'.join('| '+ ' | '.join([m['patient_id'],m['label'],m['target'],m['expected_rule']])+' |' for m in manifest)
    footer='''

## Suggested interaction checks (fictional records only)

- T01: change apple to tolerated_regularly → R004; reaction_reported → R003;
  unknown → R009. Marking a scheduled food given alone must NOT establish tolerance.
- T12: remove the explicit apple hold → R005; add it back → R010.
- T04: change currently ill to No → apple R005.
- T08: change vegan from required to preferred → egg R018 (the dietary block is
  removed, but missing preparation evidence is now visible). T28: change vegetarian
  from required to preferred → chicken R005.
- T14: change almond verification to confirmed → R002; refuted → R005.
- T15: pistachio → R013, cashew → R002, other new major allergens may → R017.
  This is review, not a newly inferred diagnosis. Never remove real clinical data
  just to make a recommendation pass.
- T17: answer readiness Yes → apple R005. T22: answer eczema None → almond R005.
- T21: all patient answers are complete; R018 is missing FOOD preparation evidence.
  No patient checkbox should fabricate that evidence.
- T11/T27: a complete profile still cannot verify product halal/kosher certification.
- T26: confirmed peanut allergy must win even while readiness is No.

## Coverage and limitations

Every R001–R019 rule is the expected winner for at least one focal example. This
does not cover every combination or prove clinical correctness. test_demo_scenarios.py
compares all 104 decisions per new patient across SQL and JavaScript, checks focal
expectations and scheduling exclusions, and exercises rendering. test_rules.py
adds focused regression cases. Browser rendering tests use a DOM stub, not a real
visual/accessibility browser audit. See RULES_AND_CHECKS.md for all checks and gaps.
'''
    experienced_guide='\n\n## Experienced eaters — start here for realistic rotation testing\n\n'
    for p in patients[-3:]:
        tolerated=[food_info[f]['name'] for f,s in p['statuses'].items() if s['status']=='tolerated_regularly']
        experienced_guide+=f"### {p['patient_id']} — {p['demo_label']}\n\n{len(tolerated)} regularly tolerated foods: "+', '.join(tolerated)+'.\n\n'
    experienced_guide+='''T29 is approximately 9 months old, T30 approximately 12 months, and T31
approximately 15 months at generation. All have complete profiles and 104 explicit
food histories. Their foods were introduced over time, with first-exposure dates
after six months of age and before their recorded last tolerated dates. Frequency
and dates are fictional histories, not recommended targets or a meal prescription.

T30's peanut is avoided_medical, with zero weekly frequency and no current
tolerance date; it must return R002 and never appear in the schedule. T31's cashew
is likewise medically avoided, pistachio is not tolerated and triggers related-food
review, and all 50 tolerated foods meet the required vegan tag. No animal food is
marked tolerated in that profile. T29 can maintain peanut because no peanut allergy
is recorded for THAT patient; food histories are patient-specific.

Mango is previously tolerated but not recent, pear is avoided by preference, and
other untried foods remain never_introduced. Only recorded regular tolerance enters
maintenance. Some new foods in allergic profiles appropriately remain on review hold.
The schedule uses only a subset of these foods, not all 15/30/50 every week.

Tests assert exact tolerated counts, no tolerated/active-allergy overlap, no mapped
ingredient or related-food conflict, no dietary conflict, date ordering and sensible
ages at first exposure, no unresolved reaction/hold overlap, and R004 for every
tolerated food. These checks test consistency, not clinical safety of a real diet.
'''
    expanded_guide='\n\n## Eight-month rule demos with expanded histories\n\n'
    expanded_guide+='The focal decision stays the same in each scenario. Younger and not-ready demos are unchanged. These are fictional histories, not feeding targets.\n\n'
    expanded_guide+='| Patient | Regularly tolerated foods |\n|---|---|\n'
    for p in patients:
        if p['patient_id'][-2:] in EXPANDED_HISTORIES:
            names=[food_info['FOOD_'+name]['name'] for name in EXPANDED_HISTORIES[p['patient_id'][-2:]].split()]
            expanded_guide+=f"| {p['patient_id']} | {len(names)}: {', '.join(names)} |\n"
    expanded_guide+='\nExisting browser profiles keep their saved versions. To see the revised defaults without touching your edits, open the updated site in a private window.\n'
    (project/'DEMO_USERS.md').write_text(header+rows+footer+experienced_guide+expanded_guide)
    return patients,manifest
