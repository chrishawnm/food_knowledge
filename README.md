# Food Allergy MVP — Quick test guide

## Run the tests

1. Install Python 3 and Node.js. Check that Terminal recognizes them with `python3 --version` and `node --version`.
2. Extract the entire `food_allergy_mvp_project.zip`. Keep the supporting files and the `docs` folder together.
3. Open Terminal in the extracted folder containing `test_rules.py`, then run:

   ```bash
   python3 test_rules.py && python3 test_demo_scenarios.py
   ```

Only those two scripts need to be run. They load the supporting files automatically and build temporary SQLite databases. You do not need to open the bundled SQLite file or launch the website. Use a fresh extraction if you want to preserve the generated files in your working copy.

## Read the output

Look for these two summary lines among the database and test messages:

```text
20 scenarios; 2080 SQL/browser decisions agree; scheduler and render smoke checks passed.
31 scenarios; 3224 SQL/browser decisions agree; scheduler and render smoke checks passed.
```

The first script runs 20 focused regression scenarios. The second runs 31 demo profiles. Each scenario compares the SQLite and browser rule IDs for all 104 foods: **(20 + 31) × 104 = 5,304 comparisons**. The demo profiles exercise all 19 rules. Each scenario also checks a prewritten expected rule for one target food in both implementations.

The verified run passed **51 of 51 scenarios**, with **5,304 of 5,304 comparisons matching**. The scripts print separate counts, not a combined total. A failed assertion prints an error; if the first script fails, `&&` prevents the second from running.
