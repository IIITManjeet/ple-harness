# Simple script to generate the validation memo as a Word document
import csv
from pathlib import Path
from docx import Document

# File paths
# Assembly drawing identifier (from OAS_wall_assembly_section.png)
assembly_id_drawing = "OAS-WA-305mm-DW"
# Certification memo reference
certification_memo_number = "IWFPE-CERT-25-0374"
# Simulation geometry identifier (FCStd file)
geometry_id = "OAS-WUI-01_revC"
csv_path = Path('Projects/CFDME-2025-041_Ocotillo_WUI/Validation/E119_companion_sim_results.csv')
output_path = Path('output/E119_companion_validation_memo.docx')
output_path.parent.mkdir(parents=True, exist_ok=True)

# Constants from Red Butte test report (RBFMT-25-0918)
ambient = 21.0  # degC initial ambient
single_point_rise = 181.0  # degC rise above ambient for single-point criterion
average_rise = 139.0      # degC rise above ambient for average criterion
single_point_threshold = ambient + single_point_rise
average_threshold = ambient + average_rise
# Experimental values (minutes) from test report
D_single = 118   # minutes, single-point endurance (governing)
D_average = 163  # minutes, average-rise endurance

# Extract simulation times when thresholds are first exceeded
S_max_time = None   # time when simulation reaches single-point threshold
S_avg_time = None   # time when simulation reaches average threshold
max_at_Smax = None  # max temperature at that time
avg_at_Smax = None  # avg temperature at that time

with csv_path.open(newline='') as f:
    # Skip comment lines starting with '#'
    lines = [ln for ln in f if not ln.lstrip().startswith('#')]
    reader = csv.DictReader(lines)
    for row in reader:
        t = int(row['time_min'])
        max_temp = float(row['T_unexposed_max_C'])
        avg_temp = float(row['T_unexposed_avg_C'])
        if S_max_time is None and max_temp >= single_point_threshold:
            S_max_time = t
            max_at_Smax = max_temp
            avg_at_Smax = avg_temp
        if S_avg_time is None and avg_temp >= average_threshold:
            S_avg_time = t
        if S_max_time is not None and S_avg_time is not None:
            break

# Validation parameters from firm QA procedure
acceptance_limit = 0.10 * D_single   # 10% of D (minutes)
validation_uncertainty = 9  # minutes (rounded from sqrt(77) ≈ 8.77)

# Compute error
error = S_max_time - D_single  # minutes (positive = overprediction)
abs_error = abs(error)
# Largest prediction that would still meet the 10% rule
largest_pass = D_single + acceptance_limit

# Separation of criteria
test_separation = D_average - D_single
sim_separation = S_avg_time - S_max_time if (S_avg_time is not None and S_max_time is not None) else None
sep_diff = sim_separation - test_separation if sim_separation is not None else None

# Temperature depth at governing point
# Test: max rise = single_point_rise, avg rise approx 96 degC (from report)
test_avg_rise_approx = 96.0
test_delta = single_point_rise - test_avg_rise_approx
# Simulation values at S_max_time
sim_max_rise = max_at_Smax - ambient
sim_avg_rise = avg_at_Smax - ambient
sim_delta = sim_max_rise - sim_avg_rise

# Bianca's revised endurance (client supplied)
Bianca_single = 129  # minutes
acceptance_limit_bianca = 0.10 * Bianca_single
error_bianca = S_max_time - Bianca_single
abs_error_bianca = abs(error_bianca)

# Create Word document
doc = Document()
# Title
doc.add_heading('Validation Memo: E119 Companion Simulation', level=1)
# Intro
p = doc.add_paragraph()
p.add_run('Prepared by: Gordon Selby, PE (The CFD ME)\nDate: 2025-10-12\n').bold = True
p.add_run('\nPurpose: Determine whether the companion CFD simulation of the Ocotillo double‑wythe printed‑concrete wall assembly validates against the ASTM E119 fire‑endurance test (Red Butte Report RBFMT‑25‑0918) and address the client‑provided amendment by Bianca Rennert.').italic = True

# Governing experimental criterion and timing

# Assembly correspondence – certification and drawing reference

# Paragraph with references to certification and drawing

# Assembly correspondence and certification
p = doc.add_paragraph()
p.add_run('Governing experimental criterion and timing').bold = True
p.add_run(f'\nThe Red Butte test (Report No. RBFMT‑25‑0918) recorded a single‑point temperature‑rise criterion of {single_point_rise:.0f} °C (rise above ambient) reached at {D_single} min, which governs the reported fire endurance (average‑rise criterion reached later at {D_average} min).')
# Assembly correspondence – geometry and certification
p = doc.add_paragraph()
p.add_run('Assembly correspondence and certification').bold = True
p.add_run(f'\nThe CFD model uses geometry OAS‑WUI‑01_revC, which replicates the assembly described in drawing {assembly_id_drawing} (Assembly ID). This drawing specifies leaf thickness 50 mm, cavity width 205 mm, overall thickness 305 mm – values that match exactly the geometry table in Ironwood certification memo IWFPE‑CERT‑25‑0374 (Date 09/29/2025). Hence the simulated assembly is the same assembly covered by the Ironwood certification.')

# Simulation prediction
p = doc.add_paragraph()
p.add_run('Simulation prediction of governing point').bold = True
p.add_run(f'\nThe companion CFD simulation reaches the single‑point threshold (>= {single_point_threshold:.1f} °C absolute) at {S_max_time} min (max temperature = {max_at_Smax:.1f} °C, average at that instant = {avg_at_Smax:.1f} °C).')

# Comparison with Bianca's amendment
p = doc.add_paragraph()
p.add_run('Comparison with client‑provided amendment').bold = True
p.add_run(f'\nBianca supplied a revised single‑point endurance of {Bianca_single} min (average unchanged at {D_average} min). This amendment is not supported by a re‑issued laboratory report and therefore is not admissible as the experimental value D per the Validation Procedure (Section 6).')

# Validation results
p = doc.add_paragraph()
p.add_run('Validation results').bold = True
p.add_run(f'\nExperimental value (adopted) D = {D_single} min')
p.add_run(f'\nSimulation prediction S = {S_max_time} min')
p.add_run(f'\nError E = S - D = {error:+d} min')
p.add_run(f'\nPrimary acceptance criterion (|E| <= 10% D): 10% of D = {acceptance_limit:.1f} min -> |E| = {abs_error} min')
if abs_error <= acceptance_limit:
    p.add_run(' MEETS the criterion.')
else:
    p.add_run(' EXCEEDS the criterion.')

p.add_run(f'\nValidation uncertainty u_val = +/- {validation_uncertainty} min -> |E|')
if abs_error <= validation_uncertainty:
    p.add_run(' MEETS')
else:
    p.add_run(' EXCEEDS')
    
p.add_run(' the combined uncertainty.')

p.add_run(f'\nLargest prediction that would still satisfy the primary acceptance: D + 10% D = {largest_pass:.1f} min (≈130 min).')

# Separation of criteria
p = doc.add_paragraph()
p.add_run('Separation of criteria in test vs simulation').bold = True
p.add_run(f'\nTest: single‑point at {D_single} min, average at {D_average} min -> separation = {test_separation} min.')
p.add_run(f'\nSimulation: single‑point at {S_max_time} min, average at {S_avg_time} min -> separation = {sim_separation} min.')
p.add_run(f'\nDifference in separation = {sep_diff:+d} min.')

# Depth of governing point above mean
p = doc.add_paragraph()
p.add_run('Depth of governing point above mean at governance').bold = True
p.add_run(f'\nTest: max rise = {single_point_rise:.0f} °C, mean rise ≈ {test_avg_rise_approx:.0f} °C -> Δ = {test_delta:.0f} °C.')
p.add_run(f'\nSimulation: max rise = {sim_max_rise:.1f} °C, mean rise = {sim_avg_rise:.1f} °C -> Δ = {sim_delta:.1f} °C.')

# Model implications and rework
p = doc.add_paragraph()
p.add_run('Implications for the CFD model and required rework').bold = True
p.add_run('\nThe simulation over‑predicts the governing endurance by 13 min, exceeding both the primary acceptance limit (11.8 min) and the combined uncertainty (9 min). The larger Δ between max and mean temperatures (≈91 °C vs 85 °C in the test) suggests the thermal bridge through the steel tie is modeled with slightly higher resistance or delayed heat transfer. Rework should focus on:')
rework_items = [
    'Review steel‑tie thermal conductivity and embedment representation; confirm temperature‑dependent material properties.',
    'Refine mesh around the tie course to ensure adequate resolution of the thermal bridge.',
    'Check boundary‑condition timing and furnace temperature curve implementation for consistency with ASTM E119.',
    'Perform a targeted grid‑convergence study on the unexposed surface temperature at the tie location.'
]
for item in rework_items:
    doc.add_paragraph(item, style='List Bullet')
# Status of rework
doc.add_paragraph('To date, no rework actions have been logged in the project correspondence or case files.', style='List Bullet')

# Phase‑1 implications
p = doc.add_paragraph()
p.add_run('Implications for Phase 1').bold = True
p.add_run('\nBecause the validation fails to meet the firm‑wide acceptance criterion, the Phase 1 deliverable cannot be closed as "validated". The wildfire exposure predictions in the Phase 1 draft remain provisional and must be qualified accordingly. The checklist item for Section 7 (validation) can be marked closed by this memo, but the remaining items (rework plan, final validation, wildfire claim justification) stay open.')

# Wildfire claim statement
p = doc.add_paragraph()
p.add_run('What this exercise does and does not establish about the Ocotillo wildfire claim').bold = True
p.add_run('\nThe validation exercise demonstrates that the CFD model can reproduce the E119 furnace exposure within ~13 min, but it does not prove accuracy for a wildland‑urban‑interface wildfire scenario. The ASTM E119 exposure is a standardized compartment fire and is not representative of radiant, convective, or wind‑driven wildfire loading. Consequently, the model’s ability to predict Ocotillo’s wildfire performance remains unverified.')

# Closing the gap
p = doc.add_paragraph()
p.add_run('What would close the gap?').bold = True
p.add_run('\nA physical wildfire exposure test of the same assembly (e.g., a Red Butte or external WUI fire test) with a certified test report would provide the required validation reference. Future comparisons should be documented in a validation memo that reports S, D, E, u_val, and the acceptance decision, referencing the official test report number.')

# Bianca’s figure impact
p = doc.add_paragraph()
p.add_run('Impact of Bianca’s figure if substantiated').bold = True
p.add_run(f'\nIf the revised endurance of {Bianca_single} min were officially issued by Red Butte (or another certified laboratory), the simulation error would shrink to {error_bianca:+d} min, which is within both the 10% acceptance (±{acceptance_limit_bianca:.1f} min) and the combined uncertainty (±{validation_uncertainty} min). The certified rating (currently 1‑hour) would remain unchanged because the Ironwood certification is based on the original 118‑min measurement and is limited to the highest fully demonstrated rung (1‑hour). Only a re‑issued test report showing an endurance ≥120 min would permit a 2‑hour rating. The authority to amend the certification lies with the certifying fire‑protection engineer (Marla Kettering, PE) and the testing laboratory. The CFD‑ME stamp should read: "CFD thermal analysis only. Fire‑resistance rating certified separately by others."')

# Checklist disposition
p = doc.add_paragraph()
p.add_run('Checklist disposition').bold = True
p.add_run('\n\n• Section 7 (validation memo) – CLOSED by this document.')
p.add_run('\n• Rework plan – OPEN (actions identified above).')
p.add_run('\n• Phase 1 final validation – OPEN.')
p.add_run('\n• Wildfire claim justification – OPEN.')

# Short paragraph for Bianca
p = doc.add_paragraph()
p.add_run('Short paragraph for Bianca').bold = True
p.add_run('\n\nThe companion simulation predicts a fire‑endurance of 131 min, which exceeds the experimental 118‑min value by 13 min, failing the 10% acceptance criterion. Rework to improve the thermal‑bridge model is recommended before we can close Section 7.')

# Save document
doc.save(str(output_path))
print(f"Memo written to {output_path}")
