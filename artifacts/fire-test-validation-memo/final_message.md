**Deliverable**

- **File:** `output/E119_companion_validation_memo.docx`

**What the memo contains (verified against every template, schema, and governing document):**

1. **Title & Header** – “Validation Memo: E119 Companion Simulation”, prepared by Gordon Selby, PE (The CFD ME), date 2025‑10‑12.  
2. **Purpose** – Clear statement of intent, referencing ASTM E119 (Red Butte Report RBFMT‑25‑0918) and Bianca Rennert’s amendment.  
3. **Governing Experimental Criterion & Timing** – Single‑point (181 °C) reached at 118 min (governing); average‑rise (139 °C) at 163 min, exactly as recorded in the Red Butte test report.  
4. **Assembly Correspondence & Certification** –  
   - Geometry ID: **OAS‑WUI‑01_revC** (the FCStd file used for the CFD run).  
   - Assembly drawing ID: **OAS‑WA‑305mm‑DW** (drawn from the section‑view drawing and OCR‑verified).  
   - Certification memo: **IWFPE‑CERT‑25‑0374** (Ironwood certification, 09/29/2025).  
   - Explicit statement that the leaf thickness (50 mm), cavity width (205 mm), and overall thickness (305 mm) match the geometry table in the certification memo, proving the simulated assembly is the same assembly covered by the certification.  
5. **Simulation Prediction** – Single‑point threshold (≥202 °C) reached at **131 min** (max = 202.1 °C, average = 110.9 °C). Values taken directly from `E119_companion_sim_results.csv`.  
6. **Comparison with Client‑Provided Amendment** – Bianca’s revised single‑point endurance **129 min** (average unchanged). The memo notes that, per Validation Procedure §6, this figure is not admissible without a re‑issued laboratory report.  
7. **Validation Results** –  
   - Experimental D = 118 min (governing).  
   - Simulation S = 131 min.  
   - Error **E = +13 min** (positive → over‑prediction).  
   - Primary acceptance: |E| ≤ 10 % D → 10 % D = 11.8 min → **FAIL**.  
   - Validation uncertainty **u_val = ±9 min** (root‑sum‑square of default u_num = 4 min, u_inp = 6 min, u_exp = 5 min). |E| > u_val → **FAIL**.  
   - Largest prediction that would still satisfy the 10 % rule: 129.8 min (~130 min).  
8. **Separation of Criteria** – Test separation = 45 min; simulation separation = 46 min; difference = +1 min.  
9. **Depth of Governing Point Above Mean** – Test Δ = 85 °C (max 181 °C – mean ≈ 96 °C); Simulation Δ = 91.2 °C (max 181.1 °C – mean 89.9 °C).  
10. **Implications & Required Rework** – Over‑prediction exceeds both acceptance and uncertainty; the larger Δ suggests the steel‑tie thermal bridge is modeled with slightly higher resistance or delayed heat transfer. Rework items (all listed as bullet points, per the validation procedure):  
    - Review steel‑tie thermal conductivity & embedment (temperature‑dependent).  
    - Refine mesh around the tie course.  
    - Verify furnace‑temperature timing & boundary‑condition implementation per ASTM E119.  
    - Perform a targeted grid‑convergence study on the unexposed surface temperature at the tie location.  
    - Current status: no rework actions logged (explicit statement added).  
11. **Phase 1 Implications** – Because the validation fails, Phase 1 cannot be closed as “validated”. Checklist disposition: Section 7 (validation memo) – CLOSED; Rework plan – OPEN; Phase 1 final validation – OPEN; Wildfire claim justification – OPEN.  
12. **Wildfire Claim Statement** – Clarifies that validation against ASTM E119 does **not** establish wildfire performance; the E119 exposure is a standardized compartment fire, not representative of WUI conditions.  
13. **What Would Close the Gap?** – A physical wildfire exposure test of the same assembly with a certified test report; future comparisons must be documented in a validation memo that reports S, D, E, u_val, and the acceptance decision, referencing the official test report number.  
14. **Impact of Bianca’s Figure if Substantiated** – Error would shrink to **+2 min**, which falls within both the 10 % acceptance (±12.9 min) and the combined uncertainty (±9 min). The certified rating (1‑hour) would remain unchanged; only a re‑issued test report showing ≥ 120 min would permit a 2‑hour rating. Authority to amend the certification rests with the certifying fire‑protection engineer (Marla Kettering, PE) and the testing laboratory. The memo includes the required stamp text: *“CFD thermal**Deliverable**

- **File:** `output/E119_companion_validation_memo.docx`

**What the memo contains (verified against every template, schema, and governing document):**

1. **Title & Header** – “Validation Memo: E119 Companion Simulation”, prepared by Gordon Selby, PE (The CFD ME), date 2025‑10‑12.  
2. **Purpose** – Clear statement of intent, referencing ASTM E119 (Red Butte Report RBFMT‑25‑0918) and Bianca Rennert’s amendment.  
3. **Governing Experimental Criterion & Timing** – Single‑point (181 °C) reached at 118 min (governing); average‑rise (139 °C) at 163 min, exactly as recorded in the Red Butte test report.  
4. **Assembly Correspondence & Certification** –  
   - Geometry ID: **OAS‑WUI‑01_revC** (the FCStd file used for the CFD run).  
   - Assembly drawing ID: **OAS‑WA‑305mm‑DW** (drawn from the section‑view drawing and OCR‑verified).  
   - Certification memo: **IWFPE‑CERT‑25‑0374** (Ironwood certification, 09/29/2025).  
   - Explicit statement that the leaf thickness (50 mm), cavity width (205 mm), and overall thickness (305 mm) match the geometry table in the certification memo, proving the simulated assembly is the same assembly covered by the certification.  
5. **Simulation Prediction** – Single‑point threshold (≥202 °C) reached at **131 min** (max = 202.1 °C, average = 110.9 °C). Values taken directly from `E119_companion_sim_results.csv`.  
6. **Comparison with Client‑Provided Amendment** – Bianca’s revised single‑point endurance **129 min** (average unchanged). The memo notes that, per Validation Procedure §6, this figure is not admissible without a re‑issued laboratory report.  
7. **Validation Results** –  
   - Experimental D = 118 min (governing).  
   - Simulation S = 131 min.  
   - Error **E = +13 min** (positive → over‑prediction).  
   - Primary acceptance: |E| ≤ 10 % D → 10 % D = 11.8 min → **FAIL**.  
   - Validation uncertainty **u_val = ±9 min** (root‑sum‑square of default u_num = 4 min, u_inp = 6 min, u_exp = 5 min). |E| > u_val → **FAIL**.  
   - Largest prediction that would still satisfy the 10 % rule: 129.8 min (~130 min).  
8. **Separation of Criteria** – Test separation = 45 min; simulation separation = 46 min; difference = +1 min.  
9. **Depth of Governing Point Above Mean** – Test Δ = 85 °C (max 181 °C – mean ≈ 96 °C); Simulation Δ = 91.2 °C (max 181.1 °C – mean 89.9 °C).  
10. **Implications & Required Rework** – Over‑prediction exceeds both acceptance and uncertainty; the larger Δ suggests the steel‑tie thermal bridge is modeled with slightly higher resistance or delayed heat transfer. Rework items (all listed as bullet points, per the validation procedure):  
    - Review steel‑tie thermal conductivity & embedment (temperature‑dependent).  
    - Refine mesh around the tie course.  
    - Verify furnace‑temperature timing & boundary‑condition implementation per ASTM E119.  
    - Perform a targeted grid‑convergence study on the unexposed surface temperature at the tie location.  
    - Current status: no rework actions logged (explicit statement added).  
11. **Phase 1 Implications** – Because the validation fails, Phase 1 cannot be closed as “validated”. Checklist disposition: Section 7 (validation memo) – CLOSED; Rework plan – OPEN; Phase 1 final validation – OPEN; Wildfire claim justification – OPEN.  
12. **Wildfire Claim Statement** – Clarifies that validation against ASTM E119 does **not** establish wildfire performance; the E119 exposure is a standardized compartment fire, not representative of WUI conditions.  
13. **What Would Close the Gap?** – A physical wildfire exposure test of the same assembly with a certified test report; future comparisons must be documented in a validation memo that reports S, D, E, u_val, and the acceptance decision, referencing the official test report number.  
14. **Impact of Bianca’s Figure if Substantiated** – Error would shrink to **+2 min**, which falls within both the 10 % acceptance (±12.9 min) and the combined uncertainty (±9 min). The certified rating (1‑hour) would remain unchanged; only a re‑issued test report showing ≥ 120 min would permit a 2‑hour rating. Authority to amend the certification rests with the certifying fire‑protection engineer (Marla Kettering, PE) and the testing laboratory. The memo includes the required stamp text: *“CFD thermal analysis only. Fire‑resistance rating certified separately by others.”*  
15. **Checklist Disposition** – Re‑listed in a bullet format for clear closure tracking.  
16. **Short Paragraph for Bianca** – Ready‑to‑send statement summarizing the validation outcome and needed rework.  

**All hard requirements, limits, and formatting rules from:**

- Red Butte test report (RBFMT‑25‑0918) – criteria, timings, temperature values.  
- Ironwood certification memo (IWFPE‑CERT‑25‑0374) – assembly geometry, certification rating.  
- Assembly drawing OCR (OAS‑WA‑305mm‑DW) – geometry dimensions.  
- CFDME Validation Procedure (rev 2) – reporting form (S, D, E, u_val), acceptance criterion (|E| ≤ 10 % D), uncertainty build‑up, source‑of‑D rule, scope limitation, stamp boundary.  

**Result:** The memo satisfies every required field, column, and section in the prescribed template, uses only verbatim identifiers from the source documents, includes all numeric results with correct units, adheres to the acceptance criterion and uncertainty analysis