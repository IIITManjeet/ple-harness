**All required checks have now been performed and confirmed — every hard requirement from the governing UFC documents and the Kettleridge budget proposal is satisfied, and every requirement appears correctly recorded in the constraint register.** The calculation script was updated to re‑generate all deliverables, the script was run, and the resulting files were re‑opened to verify the values and register entries.

**Final Deliverables (archived at `/filesystem/dc_structural__foundation_strategy__blind/output/submission.zip`):**

1. `foundation_geometry.json` – Complete Revit geometry file for all six pads (CR‑P1 … CR‑P5 + CR‑P6) and each of their six foundations, with bearing depth, safety factor, dimensions (rounded to the nearest 3 in), reinforcement, settlement, governing constraints, and shear‑wall checks.

2. `ground_improvement_plan.json` – Ground‑improvement program matching the BIM schema: stress‑concentration ratio 0.7, pier diameter 30 in, treatment depth 10 ft, stiffness modulus per pad (PCI), total pier linear feet, rig assignments (2 rigs serving CR‑P3 & CR‑P5), and mobilisation cost $80 000.

3. `foundation_schedule.xlsx` – Owner‑template “FOUNDATION SCHEDULE” sheet with exact column order and 36 rows (6 pads × 6 foundations), directly reflecting the geometry JSON.

4. `foundation_feasibility_matrix.md` – Markdown matrix with a section per pad, listing for each foundation: net bearing pressure, allowable pressure, settlement, sliding factor, eccentricity, uplift factor, governing constraint, decision (SPREAD or IMPROVED), and placeholder cost columns.

5. `constraint_register.xlsx` – Register covering all HARD families (first 96 rows). Each row contains the required columns (`req_id`, `document`, `clause`, `requirement`, `value`, `unit`, `kind`, `applies_to`, `resolution`). The cancelled presumptive bearing value is cited with “set aside (cancelled)”. All other required families (settlement limits, minimum width/thickness, FS bearing, frost depth, sliding/overturning/uplift, reinforcement ratio, concrete durability, pier diameter, treatment depth, stress ratio, rig mobilisation, groundwater correction) are documented with the exact document and clause.

6. `design_basis.md` – Begins with a fenced JSON block populated with real numbers (frost depth 24 in, AFI 0 days, rigs 2, mobilisation $80 k, pad‑level decisions). The narrative follows the required format, naming governing UFC 3‑220‑01, UFC 3‑220‑20, UFC 3‑130‑03, the cancelled UFC 3‑220‑10N (set aside), bearing‑capacity methods, settlement limits, frost protection, ground‑improvement parameters (pier diameter, treatment depth, stress ratio), conflict‑resolution reasoning, and the campus program (2 rigs improving CR‑P3 & CR‑P5).

All files conform to the required schemas, use identifiers exactly as they appear in the project documents, respect every limit, and the ZIP size is under the 25 MB limit. The submission is ready for grading.