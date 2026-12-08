#!/usr/bin/env python3
"""Build and validate the SQLite MVP database from the checked-in SQL files."""

from __future__ import annotations

import argparse
import json
import sqlite3
from rule_extensions import install as install_rule_extensions
from demo_scenarios import install as install_demo_scenarios
from pathlib import Path


TABLES = (
    "patient",
    "food_knowledge",
    "patient_allergy",
    "patient_food_status",
    "reaction_event",
    "dietary_constraint",
    "rule_catalog",
)


def build_database(output_path: Path, force: bool) -> None:
    project_dir = Path(__file__).resolve().parent

    if output_path.exists():
        if not force:
            raise SystemExit(
                f"Refusing to overwrite {output_path}. Re-run with --force if intended."
            )
        output_path.unlink()

    connection = sqlite3.connect(output_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        for filename in (
            "schema.sql",
            "seed_reference.sql",
            "seed_food_expansion.sql",
            "enrich_food_knowledge.sql",
        ):
            connection.executescript((project_dir / filename).read_text(encoding="utf-8"))

        # Authoritative nutrient rows extracted from the user-supplied USDA ZIPs.
        snapshot = json.loads((project_dir / 'usda_nutrition_snapshot.json').read_text())
        for food in snapshot['foods']:
            if food['status'] != 'nutrition_matched':
                continue
            columns = ('canonical_form', 'usda_fdc_id', 'usda_data_type',
                       'protein_g_per_100g', 'fiber_g_per_100g',
                       'default_serving_grams', 'serving_description', 'usda_source_url')
            connection.execute(
                'UPDATE food_knowledge SET ' + ', '.join(k + ' = ?' for k in columns)
                + ", nutrition_basis = 'per_100g', data_status = 'partially_sourced',"
                  ' source_reviewed_date = ?, updated_at = CURRENT_TIMESTAMP WHERE food_id = ?',
                [food[k] for k in columns] + [snapshot['reviewed_date'], food['food_id']]
            )

        evidence = json.loads((project_dir / 'food_evidence_review.json').read_text())
        for food in snapshot['foods']:
            fid = food['food_id']
            food_type = connection.execute('SELECT food_type FROM food_knowledge WHERE food_id = ?', (fid,)).fetchone()[0]
            group = ('produce' if food_type in ('fruit', 'vegetable') else
                     'grain' if food_type == 'grain' else
                     'meat' if food_type in ('meat', 'fish', 'shellfish') else
                     'nut_seed' if food_type in ('tree_nut', 'seed') or fid == 'FOOD_PEANUT' else
                     'legume' if fid in ('FOOD_PEA', 'FOOD_LENTIL') else
                     'cheese' if fid == 'FOOD_CHEESE' else 'pending')
            prep = evidence['preparation_groups'][group]
            source = evidence['sources'].get(prep['source'], {}).get('url')
            category = 'unknown'
            fpies_source = None
            if fid in evidence['fpies']['common']:
                category, fpies_source = 'commonly_reported_trigger', evidence['sources']['aaaai_fpies']['url']
            elif fid in evidence['fpies']['reported']:
                category, fpies_source = 'reported_trigger', evidence['sources']['fpies_consensus']['url']
            related = [other for pair in evidence['relationships'] if fid in pair['foods'] for other in pair['foods'] if other != fid]
            notes = (food.get('mapping_note') or food.get('reason')) + ' ' + evidence['notes'].get(fid, '')
            notes += ' Clinical review pending. FPIES unknown is not a no-risk claim. Relationship data is review-only and does not automatically exclude foods.'
            connection.execute('''UPDATE food_knowledge SET
                nutrition_match_scope = ?, preparation_source_url = ?, preparation_scope = ?,
                clinical_review_status = 'not_reviewed',
                example_servings_json = ?, fpies_evidence_category = ?, fpies_source_url = ?,
                cross_reactive_food_ids_json = ?, cross_reactivity_source_url = ?,
                anaphylaxis_evidence_category = 'unknown', anaphylaxis_source_url = NULL,
                notes = ? WHERE food_id = ?''', (
                food.get('mapping_scope', 'unresolved'), source,
                'group_guidance_only' if source else 'pending_food_specific_review',
                json.dumps([prep['text']]), category, fpies_source,
                json.dumps(related) if related else None,
                evidence['sources']['tree_nut']['url'] if related else None, notes.strip(), fid))

        install_rule_extensions(connection, project_dir)
        install_demo_scenarios(connection, project_dir)
        integrity_result = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity_result != "ok":
            raise RuntimeError(f"SQLite integrity check failed: {integrity_result}")

        foreign_key_issues = connection.execute("PRAGMA foreign_key_check").fetchall()
        if foreign_key_issues:
            raise RuntimeError(f"Foreign-key validation failed: {foreign_key_issues}")

        actual_tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name NOT LIKE 'sqlite_%'
                """
            )
        }
        if actual_tables != set(TABLES):
            raise RuntimeError(
                f"Expected exactly {len(TABLES)} tables; found {sorted(actual_tables)}"
            )

        # Validate JSON-bearing columns at build time. SQLite accepts JSON as TEXT,
        # so this catches malformed seed data before the artifact is distributed.
        json_columns = {
            "food_knowledge": (
                "cross_reactive_food_ids_json",
                "acceptable_diets_json",
                "example_servings_json",
            ),
            "patient_food_status": ("forms_tolerated_json",),
            "reaction_event": (
                "skin_symptoms_json",
                "respiratory_symptoms_json",
                "gastrointestinal_symptoms_json",
                "cardiovascular_symptoms_json",
                "neurologic_symptoms_json",
                "treatment_json",
            ),
            "rule_catalog": ("condition_json",),
        }
        for table, columns in json_columns.items():
            for column in columns:
                invalid = connection.execute(
                    f'''SELECT COUNT(*) FROM "{table}"
                        WHERE "{column}" IS NOT NULL
                          AND json_valid("{column}") = 0'''
                ).fetchone()[0]
                if invalid:
                    raise RuntimeError(
                        f"Invalid JSON in {table}.{column}: {invalid} row(s)"
                    )

        food_coverage = connection.execute(
            """
            SELECT
                COUNT(*) AS foods,
                SUM(usda_fdc_id IS NOT NULL) AS with_fdc_id,
                SUM(protein_g_per_100g IS NOT NULL) AS with_protein,
                SUM(default_serving_grams IS NOT NULL) AS with_reference_portion,
                SUM(foodon_id IS NOT NULL) AS with_foodon_id
            FROM food_knowledge
            """
        ).fetchone()
        if food_coverage != (104, 101, 101, 95, 8):
            raise RuntimeError(f"Incomplete required food coverage: {food_coverage}")

        source_status_coverage = dict(
            connection.execute(
                "SELECT data_status, COUNT(*) FROM food_knowledge GROUP BY data_status"
            )
        )
        if source_status_coverage != {"identity_only": 3, "partially_sourced": 101}:
            raise RuntimeError(
                "Unexpected food source-status coverage: "
                f"{source_status_coverage}"
            )

        expected_decisions = connection.execute(
            "SELECT (SELECT COUNT(*) FROM patient) * (SELECT COUNT(*) FROM food_knowledge)"
        ).fetchone()[0]
        actual_decisions = connection.execute(
            "SELECT COUNT(*) FROM v_patient_food_decision"
        ).fetchone()[0]
        if actual_decisions != expected_decisions:
            raise RuntimeError(
                "Decision view must return one row per patient/food pair: "
                f"expected {expected_decisions}, found {actual_decisions}"
            )

        incomplete_rule = connection.execute(
            """
            SELECT COUNT(*)
            FROM rule_catalog
            WHERE rule_id = 'R009'
              AND output_code = 'INCOMPLETE_PROFILE'
              AND active = 1
            """
        ).fetchone()[0]
        if incomplete_rule != 1:
            raise RuntimeError("Required INCOMPLETE_PROFILE rule R009 is missing")

        connection.commit()
        print(f"Created: {output_path}")
        print("Integrity check: ok")
        print("Foreign-key check: ok")
        for table in TABLES:
            count = connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            print(f"{table}: {count} rows")
        print(
            "Food coverage: "
            f"{food_coverage[1]}/{food_coverage[0]} USDA IDs, "
            f"{food_coverage[2]}/{food_coverage[0]} protein values, "
            f"{food_coverage[3]}/{food_coverage[0]} reference portions, "
            f"{food_coverage[4]}/{food_coverage[0]} verified FoodOn mappings"
        )
        print(
            "Decision coverage: "
            f"{actual_decisions}/{expected_decisions} patient-food rows"
        )
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "food_allergy_mvp.sqlite",
        help="SQLite database path (default: food_allergy_mvp.sqlite beside this script)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace an existing database at the output path.",
    )
    args = parser.parse_args()
    build_database(args.output.resolve(), args.force)


if __name__ == "__main__":
    main()
