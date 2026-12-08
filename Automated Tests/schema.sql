PRAGMA foreign_keys = ON;

BEGIN;

CREATE TABLE patient (
    patient_id TEXT PRIMARY KEY,
    date_of_birth TEXT NOT NULL,
    gestational_age_weeks REAL,
    corrected_age_months REAL,
    country_code TEXT NOT NULL DEFAULT 'US',
    solids_started INTEGER NOT NULL DEFAULT 0,
    developmentally_ready INTEGER,
    texture_level TEXT NOT NULL DEFAULT 'unknown',
    currently_ill INTEGER NOT NULL DEFAULT 0,
    eczema_severity TEXT NOT NULL DEFAULT 'unknown',
    asthma_or_wheeze INTEGER,
    record_source TEXT NOT NULL DEFAULT 'caregiver',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(date_of_birth) = 10),
    CHECK (gestational_age_weeks IS NULL OR gestational_age_weeks BETWEEN 20 AND 44),
    CHECK (corrected_age_months IS NULL OR corrected_age_months >= 0),
    CHECK (length(country_code) = 2),
    CHECK (solids_started IN (0, 1)),
    CHECK (developmentally_ready IS NULL OR developmentally_ready IN (0, 1)),
    CHECK (texture_level IN (
        'none', 'puree', 'mashed', 'soft_finger_food', 'mixed',
        'family_food', 'unknown'
    )),
    CHECK (currently_ill IN (0, 1)),
    CHECK (eczema_severity IN ('none', 'mild', 'moderate', 'severe', 'unknown')),
    CHECK (asthma_or_wheeze IS NULL OR asthma_or_wheeze IN (0, 1)),
    CHECK (record_source IN ('caregiver', 'clinician', 'imported_record', 'demo'))
);

CREATE TABLE food_knowledge (
    food_id TEXT PRIMARY KEY,
    food_name TEXT NOT NULL UNIQUE,
    canonical_form TEXT,
    food_type TEXT,
    common_allergen_group TEXT,
    is_fda_major_allergen INTEGER,
    fpies_evidence_category TEXT,
    anaphylaxis_evidence_category TEXT,
    cross_reactive_food_ids_json TEXT,
    default_serving_grams REAL,
    serving_description TEXT,
    protein_g_per_100g REAL,
    fiber_g_per_100g REAL,
    acceptable_diets_json TEXT,
    example_servings_json TEXT,
    usda_fdc_id INTEGER,
    usda_data_type TEXT,
    nutrition_basis TEXT,
    nutrition_match_scope TEXT,
    preparation_source_url TEXT,
    preparation_scope TEXT,
    clinical_review_status TEXT NOT NULL DEFAULT 'not_reviewed',
    foodon_id TEXT,
    foodon_label TEXT,
    foodon_mapping_scope TEXT,
    fda_source_url TEXT,
    usda_source_url TEXT,
    foodon_source_url TEXT,
    fpies_source_url TEXT,
    anaphylaxis_source_url TEXT,
    cross_reactivity_source_url TEXT,
    source_reviewed_date TEXT,
    data_status TEXT NOT NULL DEFAULT 'pending_source_enrichment',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (food_type IS NULL OR food_type IN (
        'fruit', 'vegetable', 'meat', 'fish', 'shellfish', 'grain',
        'legume', 'dairy', 'egg', 'tree_nut', 'seed', 'fat', 'other'
    )),
    CHECK (common_allergen_group IS NULL OR common_allergen_group IN (
        'milk', 'egg', 'fish', 'crustacean_shellfish', 'tree_nut',
        'peanut', 'wheat', 'soybean', 'sesame', 'none', 'other'
    )),
    CHECK (is_fda_major_allergen IS NULL OR is_fda_major_allergen IN (0, 1)),
    CHECK (fpies_evidence_category IS NULL OR fpies_evidence_category IN (
        'commonly_reported_trigger', 'reported_trigger', 'limited_evidence',
        'not_classified', 'unknown'
    )),
    CHECK (anaphylaxis_evidence_category IS NULL OR anaphylaxis_evidence_category IN (
        'major_allergen', 'reported', 'not_classified', 'unknown'
    )),
    CHECK (default_serving_grams IS NULL OR default_serving_grams > 0),
    CHECK (protein_g_per_100g IS NULL OR protein_g_per_100g >= 0),
    CHECK (fiber_g_per_100g IS NULL OR fiber_g_per_100g >= 0),
    CHECK (usda_data_type IS NULL OR usda_data_type IN (
        'SR Legacy', 'Foundation', 'FNDDS', 'Branded'
    )),
    CHECK (nutrition_basis IS NULL OR nutrition_basis = 'per_100g'),
    CHECK (foodon_mapping_scope IS NULL OR foodon_mapping_scope IN (
        'exact', 'preparation_neutral', 'generic', 'none'
    )),
    CHECK (data_status IN (
        'pending_source_enrichment', 'identity_only', 'partially_sourced',
        'source_verified', 'retired'
    ))
);

CREATE TABLE patient_allergy (
    patient_allergy_id INTEGER PRIMARY KEY,
    patient_id TEXT NOT NULL,
    food_id TEXT NOT NULL,
    clinical_status TEXT NOT NULL DEFAULT 'active',
    verification_status TEXT NOT NULL DEFAULT 'unconfirmed',
    mechanism TEXT NOT NULL DEFAULT 'unknown',
    diagnosis_date TEXT,
    clinician_confirmed INTEGER NOT NULL DEFAULT 0,
    confirmation_method TEXT,
    source_type TEXT NOT NULL DEFAULT 'caregiver',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patient(patient_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (food_id) REFERENCES food_knowledge(food_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE (patient_id, food_id, mechanism),
    CHECK (clinical_status IN ('active', 'inactive', 'resolved')),
    CHECK (verification_status IN (
        'unconfirmed', 'provisional', 'differential', 'confirmed',
        'refuted', 'entered_in_error'
    )),
    CHECK (mechanism IN ('ige', 'non_ige', 'fpies', 'mixed', 'unknown')),
    CHECK (clinician_confirmed IN (0, 1)),
    CHECK (
        (verification_status = 'confirmed' AND clinician_confirmed = 1)
        OR verification_status <> 'confirmed'
    ),
    CHECK (source_type IN ('caregiver', 'clinician', 'imported_record', 'demo'))
);

CREATE TABLE patient_food_status (
    patient_food_status_id INTEGER PRIMARY KEY,
    patient_id TEXT NOT NULL,
    food_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'unknown',
    first_exposure_date TEXT,
    last_exposure_date TEXT,
    last_tolerated_date TEXT,
    forms_tolerated_json TEXT,
    usual_amount_value REAL,
    usual_amount_unit TEXT,
    frequency_per_week REAL,
    exposure_count INTEGER,
    source_type TEXT NOT NULL DEFAULT 'caregiver',
    evidence_note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patient(patient_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (food_id) REFERENCES food_knowledge(food_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE (patient_id, food_id),
    CHECK (status IN (
        'never_introduced', 'tolerated_regularly',
        'previously_tolerated_not_recent', 'reaction_reported',
        'avoided_medical', 'avoided_preference', 'unknown'
    )),
    CHECK (usual_amount_value IS NULL OR usual_amount_value >= 0),
    CHECK (frequency_per_week IS NULL OR frequency_per_week >= 0),
    CHECK (exposure_count IS NULL OR exposure_count >= 0),
    CHECK (
        first_exposure_date IS NULL OR last_exposure_date IS NULL
        OR first_exposure_date <= last_exposure_date
    ),
    CHECK (
        last_tolerated_date IS NULL OR last_exposure_date IS NULL
        OR last_tolerated_date <= last_exposure_date
    ),
    CHECK (source_type IN ('caregiver', 'clinician', 'imported_record', 'demo'))
);

CREATE TABLE reaction_event (
    reaction_event_id INTEGER PRIMARY KEY,
    patient_id TEXT NOT NULL,
    food_id TEXT,
    suspected_food_text TEXT,
    food_form TEXT,
    exposure_amount_value REAL,
    exposure_amount_unit TEXT,
    occurred_at TEXT NOT NULL,
    time_to_onset_minutes INTEGER,
    skin_symptoms_json TEXT,
    respiratory_symptoms_json TEXT,
    gastrointestinal_symptoms_json TEXT,
    cardiovascular_symptoms_json TEXT,
    neurologic_symptoms_json TEXT,
    severity TEXT NOT NULL DEFAULT 'unknown',
    treatment_json TEXT,
    epinephrine_given INTEGER,
    emergency_visit INTEGER NOT NULL DEFAULT 0,
    hospitalization INTEGER NOT NULL DEFAULT 0,
    outcome TEXT,
    reported_by TEXT NOT NULL DEFAULT 'caregiver',
    clinician_review_status TEXT NOT NULL DEFAULT 'unreviewed',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patient(patient_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (food_id) REFERENCES food_knowledge(food_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CHECK (food_id IS NOT NULL OR suspected_food_text IS NOT NULL),
    CHECK (exposure_amount_value IS NULL OR exposure_amount_value >= 0),
    CHECK (time_to_onset_minutes IS NULL OR time_to_onset_minutes >= 0),
    CHECK (severity IN ('mild', 'moderate', 'severe', 'unknown')),
    CHECK (epinephrine_given IS NULL OR epinephrine_given IN (0, 1)),
    CHECK (emergency_visit IN (0, 1)),
    CHECK (hospitalization IN (0, 1)),
    CHECK (reported_by IN ('caregiver', 'clinician', 'imported_record', 'demo')),
    CHECK (clinician_review_status IN (
        'unreviewed', 'confirmed_related', 'unrelated', 'uncertain'
    ))
);

CREATE TABLE dietary_constraint (
    dietary_constraint_id INTEGER PRIMARY KEY,
    patient_id TEXT NOT NULL,
    constraint_code TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    required_or_preferred TEXT NOT NULL DEFAULT 'preferred',
    certification_required INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    details TEXT,
    source_type TEXT NOT NULL DEFAULT 'caregiver',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patient(patient_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE (patient_id, constraint_code),
    CHECK (constraint_code IN (
        'vegan', 'vegetarian', 'halal', 'kosher', 'gluten_free', 'other'
    )),
    CHECK (reason_code IN (
        'family_preference', 'religious', 'cultural', 'medical', 'other'
    )),
    CHECK (required_or_preferred IN ('required', 'preferred')),
    CHECK (certification_required IN (0, 1)),
    CHECK (active IN (0, 1)),
    CHECK (source_type IN ('caregiver', 'clinician', 'imported_record', 'demo'))
);

CREATE TABLE rule_catalog (
    rule_id TEXT NOT NULL,
    rule_version INTEGER NOT NULL DEFAULT 1,
    rule_name TEXT NOT NULL,
    rule_category TEXT NOT NULL,
    priority INTEGER NOT NULL,
    condition_json TEXT NOT NULL,
    output_code TEXT NOT NULL,
    explanation_template TEXT NOT NULL,
    source_title TEXT NOT NULL,
    source_organization TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_doi TEXT,
    source_publication_year INTEGER,
    source_section TEXT,
    evidence_strength TEXT NOT NULL,
    jurisdiction TEXT NOT NULL DEFAULT 'US',
    implementation_status TEXT NOT NULL DEFAULT 'draft',
    clinical_review_status TEXT NOT NULL DEFAULT 'not_reviewed',
    active INTEGER NOT NULL DEFAULT 1,
    effective_date TEXT,
    review_due_date TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (rule_id, rule_version),
    CHECK (rule_version > 0),
    CHECK (priority > 0),
    CHECK (rule_category IN (
        'readiness', 'medical_exclusion', 'reaction_safety',
        'maintenance', 'new_introduction', 'dietary_filter', 'referral',
        'data_quality'
    )),
    CHECK (output_code IN (
        'WAIT', 'EXCLUDE_MEDICAL', 'EXCLUDE_DIETARY',
        'CLINICIAN_REVIEW', 'MAINTAIN_IN_ROTATION', 'ELIGIBLE_NEW',
        'INCOMPLETE_PROFILE'
    )),
    CHECK (implementation_status IN (
        'draft', 'evidence_mapped', 'clinician_reviewed', 'approved', 'retired'
    )),
    CHECK (clinical_review_status IN (
        'not_reviewed', 'review_requested', 'reviewed', 'approved'
    )),
    CHECK (active IN (0, 1))
);

CREATE INDEX idx_patient_allergy_patient
    ON patient_allergy(patient_id);
CREATE INDEX idx_patient_allergy_food
    ON patient_allergy(food_id);
CREATE INDEX idx_patient_food_status_patient
    ON patient_food_status(patient_id);
CREATE INDEX idx_patient_food_status_food
    ON patient_food_status(food_id);
CREATE INDEX idx_reaction_event_patient
    ON reaction_event(patient_id);
CREATE INDEX idx_reaction_event_food
    ON reaction_event(food_id);
CREATE INDEX idx_dietary_constraint_patient
    ON dietary_constraint(patient_id);
CREATE INDEX idx_rule_catalog_active_priority
    ON rule_catalog(active, priority);

CREATE VIEW v_patient_age_months AS
SELECT
    patient_id,
    date_of_birth,
    ROUND((julianday('now') - julianday(date_of_birth)) / 30.4375, 1) AS age_months,
    corrected_age_months,
    solids_started,
    developmentally_ready,
    texture_level,
    currently_ill,
    eczema_severity
FROM patient;

CREATE VIEW v_patient_food_summary AS
SELECT
    pfs.patient_id,
    pfs.food_id,
    fk.food_name,
    pfs.status AS exposure_status,
    pfs.last_exposure_date,
    pfs.last_tolerated_date,
    pa.clinical_status AS allergy_clinical_status,
    pa.verification_status AS allergy_verification_status,
    pa.mechanism AS allergy_mechanism
FROM patient_food_status AS pfs
JOIN food_knowledge AS fk
  ON fk.food_id = pfs.food_id
LEFT JOIN patient_allergy AS pa
  ON pa.patient_id = pfs.patient_id
 AND pa.food_id = pfs.food_id
 AND pa.clinical_status = 'active';

-- Compact projection for terminal inspection and MVP prototyping. The mg/10 g
-- values are derived from the stored USDA g/100 g values, avoiding duplicate
-- nutrition fields that could drift apart.
CREATE VIEW v_food_mvp AS
SELECT
    food_id,
    food_name,
    common_allergen_group,
    fpies_evidence_category,
    anaphylaxis_evidence_category,
    ROUND(protein_g_per_100g * 100, 1) AS protein_mg_per_10g,
    ROUND(fiber_g_per_100g * 100, 1) AS fiber_mg_per_10g,
    acceptable_diets_json,
    usda_fdc_id,
    foodon_id,
    data_status
FROM food_knowledge;

-- One terminal decision for every patient/food pair. The first matching rule
-- wins in priority order. This is the executable MVP counterpart to the
-- evidence metadata in rule_catalog and is suitable for deterministic tests.
CREATE VIEW v_patient_food_decision AS
WITH patient_food_matrix AS (
    SELECT
        p.patient_id,
        p.solids_started,
        p.developmentally_ready,
        p.currently_ill,
        p.eczema_severity,
        fk.food_id,
        fk.food_name,
        fk.acceptable_diets_json,
        COALESCE(pfs.status, 'unknown') AS food_status
    FROM patient AS p
    CROSS JOIN food_knowledge AS fk
    LEFT JOIN patient_food_status AS pfs
      ON pfs.patient_id = p.patient_id
     AND pfs.food_id = fk.food_id
), decisions AS (
    SELECT
        pfm.*,
        CASE
            WHEN pfm.solids_started = 0
              OR pfm.developmentally_ready <> 1
              OR pfm.currently_ill = 1
                THEN 'R001'
            WHEN EXISTS (
                SELECT 1
                FROM patient_allergy AS pa
                WHERE pa.patient_id = pfm.patient_id
                  AND pa.food_id = pfm.food_id
                  AND pa.clinical_status = 'active'
                  AND pa.verification_status = 'confirmed'
                  AND pa.mechanism = 'fpies'
            ) THEN 'R006'
            WHEN EXISTS (
                SELECT 1
                FROM patient_allergy AS pa
                WHERE pa.patient_id = pfm.patient_id
                  AND pa.food_id = pfm.food_id
                  AND pa.clinical_status = 'active'
                  AND pa.verification_status = 'confirmed'
            ) THEN 'R002'
            WHEN pfm.food_id = 'FOOD_PEANUT'
              AND pfm.food_status = 'never_introduced'
              AND (
                  pfm.eczema_severity = 'severe'
                  OR EXISTS (
                      SELECT 1
                      FROM patient_allergy AS egg_allergy
                      WHERE egg_allergy.patient_id = pfm.patient_id
                        AND egg_allergy.food_id = 'FOOD_EGG'
                        AND egg_allergy.clinical_status = 'active'
                        AND egg_allergy.verification_status IN (
                            'provisional', 'differential', 'confirmed'
                        )
                  )
              ) THEN 'R008'
            WHEN pfm.food_status IN ('reaction_reported', 'avoided_medical')
              OR EXISTS (
                  SELECT 1
                  FROM reaction_event AS re
                  WHERE re.patient_id = pfm.patient_id
                    AND re.food_id = pfm.food_id
                    AND re.clinician_review_status <> 'unrelated'
              ) THEN 'R003'
            WHEN EXISTS (
                SELECT 1
                FROM dietary_constraint AS dc
                WHERE dc.patient_id = pfm.patient_id
                  AND dc.active = 1
                  AND dc.required_or_preferred = 'required'
                  AND dc.constraint_code IN ('halal', 'kosher')
            ) THEN 'R009'
            WHEN EXISTS (
                SELECT 1
                FROM dietary_constraint AS dc
                WHERE dc.patient_id = pfm.patient_id
                  AND dc.active = 1
                  AND dc.required_or_preferred = 'required'
                  AND dc.constraint_code IN ('vegan', 'vegetarian', 'gluten_free')
                  AND NOT EXISTS (
                      SELECT 1
                      FROM json_each(COALESCE(pfm.acceptable_diets_json, '[]')) AS diet
                      WHERE diet.value = dc.constraint_code
                  )
            ) THEN 'R007'
            WHEN pfm.food_status = 'tolerated_regularly' THEN 'R004'
            WHEN pfm.food_status = 'never_introduced' THEN 'R005'
            ELSE 'R009'
        END AS rule_id
    FROM patient_food_matrix AS pfm
)
SELECT
    d.patient_id,
    d.food_id,
    d.food_name,
    d.food_status,
    rc.output_code AS decision_code,
    d.rule_id,
    rc.priority,
    rc.explanation_template AS explanation,
    rc.source_title,
    rc.source_organization,
    rc.source_url,
    rc.clinical_review_status
FROM decisions AS d
JOIN rule_catalog AS rc
  ON rc.rule_id = d.rule_id
 AND rc.rule_version = 1
 AND rc.active = 1;

COMMIT;
