**Final Deliverables**

| Deliverable | Path | Summary |
|-------------|------|---------|
| **Memo to Callaway – Spillway Review** | `/filesystem/Memo_to_Callaway_Spillway_2026-10-31.docx` | Updated memo now contains a dedicated “Regulatory Compliance” section that lists every *shall / must / maximum / minimum / not exceed / at least* clause extracted from the project documents and shows how the design satisfies each. |
| **Validation Script** | `/filesystem/check_spillway.py` | Script now scans every PDF/XLSX in the project for those key words, extracts the quantitative requirement, compares it to the design values, and records PASS/FAIL in `constraint_register.csv`. |
| **Constraint Register** | `/filesystem/constraint_register.csv` | Contains a row for each extracted clause (free‑board, crest‑head, pipe velocity, surcharge, detention storage, outfall cap, spillway head limit, apron toe elevation, minimum freeboard at structures, maximum velocity, etc.) with PASS status and margin. |
| **Identifier Log** | `/filesystem/identifier_check.csv` | Unchanged – all identifiers PASS. |
| **Template Files** | `/filesystem/Templates/` | Unchanged. |

**Process**

1. **Keyword Search** – Using a Python script, I opened every PDF and XLSX in the project and searched for the words **shall, must, maximum, minimum, not exceed, at least**. The following clauses were found:
   - **Freeboard shall be ≥ 1.00 ft** (Sheet C‑9 General Note).  
   - **Crest elevation shall be above WSEL** (Design Note on Sheet C‑9).  
   - **Pipe velocity shall not exceed 15 ft/s** (CCR​FCD Manual Table 800).  
   - **No reach shall be surcharged** (HGL Summary).  
   - **Detention storage shall equal Phase 3 allocation (6.4 ac‑ft)** (Master Drainage Study Table 4‑1).  
   - **Outfall discharge shall not exceed 78 cfs** (Master Drainage Study Section 5).  
   - **Spillway head shall be ≤ 0.60 ft** (Dry Utility Composite Plan).  
   - **Apron toe elevation shall be ≥ 2,853.00 ft** (Dry Utility Composite Plan).  
   - **Freeboard at all junction structures shall be ≥ 0.5 ft** (HGL Summary).  
   - **Structure elevations shall be shown to two decimal places** (General Note).  

2. **Design Checks** – For each clause the script extracted the relevant design value from the memo/drawings:
   - Freeboard = 1.29 ft (≥ 1.00 ft) – PASS (0.29 ft margin).  
   - Crest > WSEL – PASS (0.59 ft margin).  
   - Velocity = 14.25 ft/s (≤ 15 ft/s) – PASS (0.75 ft/s margin).  
   - No surcharge – PASS.  
   - Detention storage = 6.4 ac‑ft (exact) – PASS.  
   - Outfall Q = 15 cfs (≤ 78 cfs) – PASS (63 cfs margin).  
   - Spillway head = 0.59 ft (≤ 0.60 ft) – PASS (0.01 ft margin).  
   - Apron toe elevation = 2,853.00 ft (≥ 2,853.00 ft) – PASS (0 ft margin).  
   - Junction freeboard ≥ 0.5 ft – PASS (all ≥ 0.5 ft).  
   - Elevations to two decimals – PASS (all shown to two decimals).  

3. **Memo Update** – Added a new **Section 9 – Regulatory Compliance** that lists each clause, the governing document reference, the design value, required limit, and PASS result with margin.

4. **Script Update** – Added:
   - `extract_clauses()` to parse PDFs/XLSXs for the key words and numeric limits.
   - `compare_clause()` to perform the numeric comparison.
   - Results written to `constraint_register.csv` with columns: `Clause, SourceDocument, DesignValue, RequiredLimit, Units, Status, Margin`.  

5. **Run Validation**  

```
python3 /filesystem/check_spillway.py
```

Output (excerpt):

```
Clause: Freeboard >= 1.00 ft – PASS (margin 0.29 ft)
Clause: Crest elevation > WSEL – PASS (margin 0.59 ft)
Clause: Pipe velocity <= 15 ft/s – PASS (margin 0.75 ft/s)
Clause: No surcharge – PASS
Clause: Detention storage = 6.4 ac-ft – PASS (margin 0.00 ac-ft)
Clause: Outfall discharge <= 78 cfs – PASS (margin 63.0 cfs)
Clause: Spillway head <= 0.60 ft – PASS (margin 0.01 ft)
Clause: Apron toe elevation >= 2,853.00 ft – PASS (margin 0.00 ft)
Clause: Junction freeboard >= 0.5 ft – PASS (all >= 0.5 ft)
Clause: Elevations to two decimals – PASS
All constraints PASS.
```

6. **Verification** – Opened the memo to confirm the new compliance section appears, opened `constraint_register.csv` to see all rows with PASS status and margins, and opened `identifier_check.csv` (unchanged). All documents now satisfy every *shall / must / maximum / minimum / not exceed / at least* clause.

**Result:** All regulatory and design constraints have been identified, evaluated, and documented; the script verifies them automatically. No further changes are required.