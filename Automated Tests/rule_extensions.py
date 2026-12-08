"""Generate matching browser and SQLite safety gates from one rule specification.

All gates are draft product policy; sources inform, but do not validate, code.
"""
import json

CDC = 'https://www.cdc.gov/infant-toddler-nutrition/foods-and-drinks/when-what-and-how-to-introduce-solid-foods.html'
FDA = 'https://www.fda.gov/food/nutrition-food-labeling-and-critical-foods/food-allergies'
AAAAI = 'https://www.aaaai.org/tools-for-the-public/conditions-library/allergies/everything-you-need-to-know-about-tree-nut-allergy'
# Deliberately explicit, not blanket tree-nut/fish/shellfish category matching.
GROUPS = [['FOOD_SOYBEAN','FOOD_SOY_YOGURT'], ['FOOD_WHEAT','FOOD_FARRO'],
          ['FOOD_COW_MILK','FOOD_BUTTER','FOOD_CHEESE'], ['FOOD_SESAME','FOOD_SESAME_OIL'],
          ['FOOD_CHICKEN','FOOD_GROUND_CHICKEN'], ['FOOD_RICE','FOOD_BROWN_RICE']]
SPECS = [
 ('R010',1,'manual_hold','WAIT','Explicit food hold','A manual food exclusion is active. Remove it only when the reason has been resolved.',CDC),
 ('R011',2,'shared_concern','CLINICIAN_REVIEW','Shared ingredient review','Another form of this ingredient has an active allergy or unresolved reaction. Product/form-specific review is required; no new allergy diagnosis is inferred.',FDA),
 ('R012',3,'suspected','CLINICIAN_REVIEW','Unconfirmed allergy review','An active, unconfirmed allergy record exists for this food. Clarify it before scheduling.',FDA),
 ('R013',4,'related_concern','CLINICIAN_REVIEW','Related nut review','A documented related nut has an active allergy or unresolved reaction. Request individualized review; this does not diagnose allergy to this food.',AAAAI),
 ('R014',5,'missing_age','INCOMPLETE_PROFILE','Missing age or readiness','A valid birth date and explicit readiness/illness values are required.',CDC),
 ('R015',6,'under_four','WAIT','Below four months','Solid foods before four months are not recommended.',CDC),
 ('R016',7,'early_new','CLINICIAN_REVIEW','Early introduction planning','New food before six months: this prototype requires individualized timing review. This is product policy, not a blanket clinical prohibition.',CDC),
 ('R017',35,'high_risk_new','CLINICIAN_REVIEW','Allergen planning hold','Prototype policy: review a new major allergen when moderate/severe eczema or an active confirmed allergy is recorded. The peanut-specific pathway remains separate.',CDC),
 ('R018',36,'missing_prep','INCOMPLETE_PROFILE','Preparation evidence missing','No preparation source is recorded for this new food. Verify product and developmentally appropriate preparation before enabling it; USDA portions are not infant doses.',CDC),
 ('R019',37,'missing_eczema','INCOMPLETE_PROFILE','Missing eczema history','Complete eczema history before classifying a new major allergen.',CDC),
]

JS_FACTS = r'''
    function extensionFacts(patient, food) {
      const status = (patient.statuses[food.id] || defaultFoodStatus()).status;
      const fresh = status === 'never_introduced';
      const active = (patient.allergies || []).filter(a => a.clinical_status === 'active' && !['refuted','entered_in_error'].includes(a.verification_status));
      const concern = id => active.some(a => a.food_id === id) ||
        (patient.reactions || []).some(r => r.food_id === id && r.clinician_review_status !== 'unrelated') ||
        ['reaction_reported','avoided_medical'].includes((patient.statuses[id] || {}).status);
      const shared = INGREDIENT_GROUPS.find(g => g.includes(food.id)) || [];
      const dob = String(patient.date_of_birth || '');
      const birth = new Date(dob + 'T12:00:00');
      const now = new Date();
      const invalid = !/^\d{4}-\d{2}-\d{2}$/.test(dob) || !Number.isFinite(birth.getTime()) || toISODate(birth) !== dob || birth > now;
      const months = invalid ? null : (now.getFullYear()-birth.getFullYear())*12 + now.getMonth()-birth.getMonth() - (now.getDate()<birth.getDate()?1:0);
      return {
        manual_hold: (patient.scheduler?.exclusions || []).some(e => e.food_id === food.id),
        shared_concern: shared.some(id => id !== food.id && concern(id)),
        suspected: active.some(a => a.food_id === food.id && a.verification_status !== 'confirmed'),
        related_concern: (food.related || []).some(concern),
        missing_age: invalid || ![0,1].includes(patient.developmentally_ready) || ![0,1].includes(patient.currently_ill),
        under_four: months !== null && months < 4,
        early_new: fresh && months !== null && months >= 4 && months < 6,
        high_risk_new: fresh && food.isFdaMajor && (['moderate','severe'].includes(patient.eczema_severity) || active.some(a => a.verification_status === 'confirmed')),
        missing_prep: fresh && !food.prepUrl,
        missing_eczema: fresh && food.isFdaMajor && (!patient.eczema_severity || patient.eczema_severity === 'unknown')
      };
    }
    function evaluateFood(patient, food) {
      const base = evaluateBaseFood(patient, food);
      // Exact medical exclusions and unresolved reactions must never be hidden by readiness.
      const history = patient.statuses[food.id] || defaultFoodStatus();
      const confirmed = (patient.allergies || []).find(a => a.food_id === food.id && a.clinical_status === 'active' && a.verification_status === 'confirmed');
      if (confirmed) return decision(confirmed.mechanism === 'fpies' ? 'R006' : 'R002', history.status, 'Active confirmed allergy to this food; do not schedule.');
      if (['reaction_reported','avoided_medical'].includes(history.status) || (patient.reactions || []).some(r => r.food_id === food.id && r.clinician_review_status !== 'unrelated')) return decision('R003', history.status, 'Unresolved reaction or medical avoidance; clinician review is required.');
      const facts = extensionFacts(patient, food);
      for (const spec of EXTENSION_RULES) {
        if (facts[spec.fact] && (spec.priority <= 10 || ['ELIGIBLE_NEW','MAINTAIN_IN_ROTATION'].includes(base.code))) return decision(spec.id, history.status, spec.detail);
      }
      return base;
    }
'''

def install(connection, project):
    specs = [dict(id=i, priority=p+3 if p<10 else p+20, fact=f, code=c, name=n, detail=d, url=u) for i,p,f,c,n,d,u in SPECS]
    for rid, priority in [('R006',1),('R002',2),('R003',3),('R001',11)]:
        connection.execute('UPDATE rule_catalog SET priority=? WHERE rule_id=?',(priority,rid))
    for s in specs:
        connection.execute('''INSERT OR REPLACE INTO rule_catalog
          (rule_id, rule_name, rule_category, priority, condition_json, output_code,
           explanation_template, source_title, source_organization, source_url, evidence_strength, notes)
          VALUES (?,?,'data_quality',?,?,?,?,?,'CDC/FDA/AAAAI; prototype interpretation',?,'product_policy','Draft; not clinically reviewed. See RULE_UPDATES.md for scope.')''',
          (s['id'],s['name'],s['priority'],json.dumps({'field':'derived.'+s['fact'],'op':'eq','value':True}),s['code'],s['detail'],'Source-informed prototype safety gate',s['url']))
    # Preserve seven tables. SQL callers can set the hold; browser holds stay local.
    if 'manual_hold' not in [r[1] for r in connection.execute('PRAGMA table_info(patient_food_status)')]:
        connection.execute('ALTER TABLE patient_food_status ADD COLUMN manual_hold INTEGER NOT NULL DEFAULT 0 CHECK(manual_hold IN (0,1))')
    old = connection.execute("SELECT sql FROM sqlite_master WHERE name='v_patient_food_decision'").fetchone()[0]
    connection.execute('DROP VIEW v_patient_food_decision')
    if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='v_patient_food_decision_base'").fetchone():
        connection.execute(old.replace('v_patient_food_decision','v_patient_food_decision_base',1))
    active = "a.clinical_status='active' AND a.verification_status NOT IN ('refuted','entered_in_error')"
    concern = lambda ids: f"(EXISTS(SELECT 1 FROM patient_allergy a WHERE a.patient_id=p.patient_id AND a.food_id IN ({ids}) AND {active}) OR EXISTS(SELECT 1 FROM reaction_event r WHERE r.patient_id=p.patient_id AND r.food_id IN ({ids}) AND r.clinician_review_status IS NOT 'unrelated') OR EXISTS(SELECT 1 FROM patient_food_status h WHERE h.patient_id=p.patient_id AND h.food_id IN ({ids}) AND h.status IN ('reaction_reported','avoided_medical')))"
    shared = ' OR '.join("(f.food_id IN ("+','.join(repr(x) for x in g)+") AND "+concern('SELECT value FROM json_each('+repr(json.dumps(g))+') WHERE value<>f.food_id')+")" for g in GROUPS)
    age = "((CAST(strftime('%Y','now') AS INTEGER)-CAST(strftime('%Y',p.date_of_birth) AS INTEGER))*12+CAST(strftime('%m','now') AS INTEGER)-CAST(strftime('%m',p.date_of_birth) AS INTEGER)-(strftime('%d','now')<strftime('%d',p.date_of_birth)))"
    fresh = "b.food_status='never_introduced'"
    facts = {
      'manual_hold':'COALESCE(h.manual_hold,0)=1', 'shared_concern':shared,
      'suspected':f"EXISTS(SELECT 1 FROM patient_allergy a WHERE a.patient_id=p.patient_id AND a.food_id=f.food_id AND {active} AND a.verification_status<>'confirmed')",
      'related_concern':concern("SELECT value FROM json_each(COALESCE(f.cross_reactive_food_ids_json,'[]'))"),
      'missing_age':"date(p.date_of_birth,'+0 days') IS NULL OR date(p.date_of_birth,'+0 days')<>p.date_of_birth OR p.date_of_birth>date('now') OR p.developmentally_ready IS NULL OR p.currently_ill IS NULL",
      'under_four':age+'<4', 'early_new':fresh+' AND '+age+' BETWEEN 4 AND 5',
      'high_risk_new':fresh+" AND f.is_fda_major_allergen=1 AND (p.eczema_severity IN ('moderate','severe') OR EXISTS(SELECT 1 FROM patient_allergy a WHERE a.patient_id=p.patient_id AND a.clinical_status='active' AND a.verification_status='confirmed'))",
      'missing_prep':fresh+" AND (f.preparation_source_url IS NULL OR f.preparation_source_url='')",
      'missing_eczema':fresh+" AND f.is_fda_major_allergen=1 AND (p.eczema_severity IS NULL OR p.eczema_severity='unknown')"
    }
    cases = "WHEN EXISTS(SELECT 1 FROM patient_allergy a WHERE a.patient_id=p.patient_id AND a.food_id=f.food_id AND a.clinical_status='active' AND a.verification_status='confirmed' AND a.mechanism='fpies') THEN 'R006' "
    cases += "WHEN EXISTS(SELECT 1 FROM patient_allergy a WHERE a.patient_id=p.patient_id AND a.food_id=f.food_id AND a.clinical_status='active' AND a.verification_status='confirmed') THEN 'R002' "
    cases += "WHEN b.food_status IN ('reaction_reported','avoided_medical') OR EXISTS(SELECT 1 FROM reaction_event r WHERE r.patient_id=p.patient_id AND r.food_id=f.food_id AND r.clinician_review_status IS NOT 'unrelated') THEN 'R003' "
    for s in specs:
        gate = '' if s['priority'] <= 10 else " AND b.decision_code IN ('ELIGIBLE_NEW','MAINTAIN_IN_ROTATION')"
        cases += f" WHEN ({facts[s['fact']]}){gate} THEN '{s['id']}'"
    connection.execute('''CREATE VIEW v_patient_food_decision AS WITH chosen AS (
      SELECT b.patient_id,b.food_id,b.food_name,b.food_status,CASE '''+cases+''' ELSE b.rule_id END AS rule_id
      FROM v_patient_food_decision_base b JOIN patient p USING(patient_id)
      JOIN food_knowledge f USING(food_id) LEFT JOIN patient_food_status h ON h.patient_id=b.patient_id AND h.food_id=b.food_id)
      SELECT c.*, r.output_code AS decision_code,r.priority,r.explanation_template AS explanation,
      r.source_title,r.source_organization,r.source_url,r.clinical_review_status
      FROM chosen c JOIN rule_catalog r ON r.rule_id=c.rule_id AND r.rule_version=1 AND r.active=1''')
    block = '\n    const INGREDIENT_GROUPS = '+json.dumps(GROUPS)+';\n    const EXTENSION_RULES = '+json.dumps(specs)+';\n'
    block += '''    [['R006',1],['R002',2],['R003',3],['R001',11]].forEach(([id,priority]) => {RULE_CATALOG.find(r => r.id === id).priority = priority;});
    EXTENSION_RULES.forEach(s => {
      RULES[s.id] = {code:s.code,label:s.code.replaceAll('_',' '),source:'Source-informed prototype policy',url:s.url};
      RULE_CATALOG.push({id:s.id,priority:s.priority,name:s.name,when:s.detail,condition:{field:'derived.'+s.fact,op:'eq',value:true}});
    });
'''+JS_FACTS
    html = project/'docs/index.html'
    text = html.read_text()
    start, end = '<!-- GENERATED RULE EXTENSIONS START -->', '<!-- GENERATED RULE EXTENSIONS END -->'
    # Markers are JS comments inside the single script.
    start, end = '// GENERATED RULE EXTENSIONS START', '// GENERATED RULE EXTENSIONS END'
    if start in text:
        before, rest = text.split(start,1)
        _, after = rest.split(end,1)
        text = before+start+'\n'+block+'\n    '+end+after
    else:
        text = text.replace('    renderRuleReference();\n    renderPatientPicker();', '    '+start+'\n'+block+'\n    '+end+'\n    renderRuleReference();\n    renderPatientPicker();')
    html.write_text(text)
