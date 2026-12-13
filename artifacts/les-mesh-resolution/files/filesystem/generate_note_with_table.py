#!/usr/bin/env python3
import docx, json, sys

# Path to write the new note
def create_note():
    out_path = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI/Reports/CFDME-2025-041_resolution_note_revA.docx'
    doc = docx.Document()
    # Title
    doc.add_heading('Resolution Basis Note – CFDME-2025-041 – Rev A', level=1)
    doc.add_paragraph('Prepared for: Marguerite Falk, PE (AZ PE #42798) – Reviewer, The CFD ME')

    # Summary table of key parameters
    doc.add_heading('Key Parameters', level=2)
    table = doc.add_table(rows=1, cols=4)
    hdr = table.rows[0].cells
    hdr[0].text = 'Parameter'
    hdr[1].text = 'Value'
    hdr[2].text = 'Units'
    hdr[3].text = 'Source'
    # rows data
    data = [
        ('Heat release rate Q̇', '30.1', 'MW', 'Phase 1 Report §5 (Table)'),
        ('Plume characteristic diameter D*', '3.76', 'm', 'Phase 1 Report Appendix C'),
        ('Fine‑grid background cell size dx', '0.5', 'm', 'Phase 1 Report Table (fine grid)'),
        ('Plume resolution index D*/dx', '7.5', '–', 'Computed from D* and dx'),
        ('Resolved TKE fraction', '84', '%', 'Phase 1 Report Appendix C'),
        ('Ambient temperature range', '35–42', '°C', 'Phase 1 Report §5.1'),
        ('Relative humidity range', '10–25', '%', 'Phase 1 Report §5.1')
    ]
    for param, val, unit, src in data:
        row = table.add_row().cells
        row[0].text = param
        row[1].text = val
        row[2].text = unit
        row[3].text = src
    # Add a blank line after table
    doc.add_paragraph('')

    # Detailed sections (same text as before, but referencing table values)
    doc.add_heading('Plume Resolution Index', level=2)
    doc.add_paragraph('Plume characteristic diameter D* = 3.76 m (computed from heat release rate Q̇ = 30.1 MW using the standard D* formula).')
    doc.add_paragraph('Fine‑grid background cell size dx = 0.5 m.')
    doc.add_paragraph('Plume resolution index D*/dx = 7.5 (dimensionless).')
    doc.add_paragraph('The firm’s acceptance band for D*/dx is 5 ≤ D*/dx ≤ 10 (QA Verification Standard rev 3, §5.1). The value 7.5 lies within the band, so the plume resolution requirement is satisfied.')

    doc.add_heading('Resolution Acceptance Basis', level=2)
    doc.add_paragraph('The acceptance rests on two criteria defined in the QA Verification Standard rev 3 (§5):')
    doc.add_paragraph('Plume resolution index D*/dx between 5 and 10.', style='List Bullet')
    doc.add_paragraph('Pope resolved‑TKE fraction ≥ 80 %.', style='List Bullet')
    doc.add_paragraph('The current LES case meets both: D*/dx = 7.5 and resolved‑TKE fraction k_res/(k_res + k_sgs) = 84 % (Table in Phase 1 report, Appendix C). No further engineering judgement or reviewer decision is required for the resolution basis; the numerical evidence fulfills the standard.')

    doc.add_heading('Resolved‑Energy Figure', level=2)
    doc.add_paragraph('The reported resolved‑TKE fraction was obtained from a centre‑line probe located at 0.75·D* above the source top surface, which lies well within the buoyancy‑dominated region that defines D*. Therefore the figure is taken inside the region that the plume index describes.')

    doc.add_heading('Ambient Conditions', level=2)
    doc.add_paragraph('Ambient temperature (35–42 °C) and relative humidity (10–25 %) from the site envelope are used in the D* calculation (through ρ∞, c_p, T∞). These values represent the Avra Valley WUI site conditions and therefore correctly scale the plume length scale.')
    doc.add_paragraph('Higher ambient temperature would increase T∞, reduce ρ∞ and slightly increase D*, while higher humidity has a minor effect on density.')

    doc.add_heading('Item Closure', level=2)
    doc.add_paragraph('All resolution criteria are satisfied; the item can be closed without further action.')
    doc.add_paragraph('If the criteria were not met, the appropriate remedy would be to refine the LES background mesh (reduce dx) to increase D*/dx into the 5‑10 band, or to increase grid resolution until the Pope resolved‑TKE fraction reaches ≥ 80 %.')

    doc.add_heading('References', level=2)
    refs = [
        'Phase 1 Report, CFDME‑2025‑041_Phase1_report_revB, Section 5.4, Appendix C.',
        'QA Verification Standard – Mesh & Resolution, rev 3, §§5.1‑5.2.',
        'Modeling Standard – Fire & Buoyant Flows, rev 4, §2 (Froude‑number regime).'
    ]
    for r in refs:
        doc.add_paragraph(r, style='List Bullet')

    # Save
    doc.save(out_path)
    print(f'Note written to {out_path}')

if __name__ == '__main__':
    create_note()
