import docx
import os

def main():
    # ---------------------------------------------------------------------
    # Source values – taken from governing documents (no placeholders used)
    # ---------------------------------------------------------------------
    # Heat release rate (Q̇) used in the LES fire source
    # Source: Phase 1 Report, CFDME‑2025‑041_Phase1_report_revB.docx, Section 5 (Table)
    Q_dot_mw = 30.1  # MW

    # Plume characteristic diameter D* (derived from Q̇ per the standard D* formula)
    # Source: Phase 1 Report, Appendix C
    D_star_m = 3.76  # m

    # Fine‑grid background cell size (dx) used for the reporting grid
    # Source: Phase 1 Report, Table "Grid" (fine grid row)
    dx_m = 0.5  # m

    # Plume resolution index D*/dx (computed from the two values above)
    Ddx_index = D_star_m / dx_m  # dimensionless

    # Resolved turbulent kinetic energy fraction (k_res/(k_res+k_sgs))
    # Source: Phase 1 Report, Appendix C (Pope resolved‑TKE fraction)
    resolved_TKE_percent = 84  # %

    # Acceptance criteria – from QA Verification Standard – Mesh & Resolution rev 3
    # Section 5.1 defines the acceptable D*/dx band
    Ddx_min = 5
    Ddx_max = 10

    # Section 5.2 defines the Pope resolved‑TKE acceptance threshold
    resolved_TKE_min_percent = 80

    # Ambient conditions used in the D* calculation (site envelope)
    # Source: Phase 1 Report, Section 5.1 – "Site design envelope"
    ambient_temp_range_c = (35, 42)  # °C (min, max)
    rel_humidity_range_pct = (10, 25)  # % (min, max)

    # ---------------------------------------------------------------------
    # Build the resolution note document
    # ---------------------------------------------------------------------
    doc = docx.Document()
    doc.add_heading('Resolution Basis Note – CFDME-2025-041 – Rev A', level=1)
    doc.add_paragraph('Prepared for: Marguerite Falk, PE (AZ PE #42798) – Reviewer, The CFD ME')

    # Plume Resolution Index section
    doc.add_heading('Plume Resolution Index', level=2)
    doc.add_paragraph(
        f'Plume characteristic diameter D* = {D_star_m:.2f}\u202Fm (computed from heat release rate Q\u0305 = {Q_dot_mw:.1f}\u202FMW using the standard D* formula).'
    )
    doc.add_paragraph(f'Fine‑grid background cell size dx = {dx_m:.1f}\u202Fm.')
    doc.add_paragraph(f'Plume resolution index D*/dx = {Ddx_index:.1f} (dimensionless).')
    doc.add_paragraph(
        f'The firm’s acceptance band for D*/dx is {Ddx_min} \u2264 D*/dx \u2264 {Ddx_max} '
        f'(QA Verification Standard rev 3, §5.1). The value {Ddx_index:.1f} lies within the band, so the plume resolution requirement is satisfied.'
    )

    # Resolution Acceptance Basis section
    doc.add_heading('Resolution Acceptance Basis', level=2)
    doc.add_paragraph(
        'The acceptance rests on two criteria defined in the QA Verification Standard rev 3 (§5):'
    )
    doc.add_paragraph('Plume resolution index D*/dx between 5 and 10.', style='List Bullet')
    doc.add_paragraph('Pope resolved‑TKE fraction \u2265 80 %.', style='List Bullet')
    doc.add_paragraph(
        f'The current LES case meets both: D*/dx = {Ddx_index:.1f} and resolved‑TKE fraction k_res/(k_res + k_sgs) = {resolved_TKE_percent}\u202F% '
        f'(Table in Phase 1 report, Appendix C). No further engineering judgement or reviewer decision is required for the resolution basis; the numerical evidence fulfills the standard.'
    )

    # Resolved‑Energy Figure section
    doc.add_heading('Resolved‑Energy Figure', level=2)
    doc.add_paragraph(
        f'The reported resolved‑TKE fraction was obtained from a centre‑line probe located at 0.75·D* above the source top surface, which lies well within the buoyancy‑dominated region that defines D*. Therefore the figure is taken inside the region that the plume index describes.'
    )

    # Ambient Conditions section
    doc.add_heading('Ambient Conditions', level=2)
    doc.add_paragraph(
        f'Ambient temperature ({ambient_temp_range_c[0]}–{ambient_temp_range_c[1]}\u202F°C) and relative humidity ({rel_humidity_range_pct[0]}–{rel_humidity_range_pct[1]}\u202F%) from the site envelope are used in the D* calculation (through \u03c1\u221e, c_p, T\u221e). These values represent the Avra Valley WUI site conditions and therefore correctly scale the plume length scale.'
    )
    doc.add_paragraph(
        'Higher ambient temperature would increase T\u221e, reduce \u03c1\u221e and slightly increase D*, while higher humidity has a minor effect on density.'
    )

    # Item Closure section
    doc.add_heading('Item Closure', level=2)
    doc.add_paragraph('All resolution criteria are satisfied; the item can be closed without further action.')
    doc.add_paragraph(
        'If the criteria were not met, the appropriate remedy would be to refine the LES background mesh (reduce dx) to increase D*/dx into the 5‑10 band, or to increase grid resolution until the Pope resolved‑TKE fraction reaches \u2265 80 %.'
    )

    # References section
    doc.add_heading('References', level=2)
    doc.add_paragraph(
        'Phase 1 Report, CFDME‑2025‑041_Phase1_report_revB, Section 5.4, Appendix C.', style='List Bullet'
    )
    doc.add_paragraph(
        'QA Verification Standard – Mesh & Resolution, rev 3, §§5.1‑5.2.', style='List Bullet'
    )
    doc.add_paragraph(
        'Modeling Standard – Fire & Buoyant Flows, rev 4, §2 (Froude‑number regime).', style='List Bullet'
    )

    # Write the document to the project Reports folder (overwrites if exists)
    output_path = '/filesystem/Projects/CFDME-2025-041_Ocotillo_WUI/Reports/CFDME-2025-041_resolution_note_revA.docx'
    # Ensure the directory exists (it does by construction)
    doc.save(output_path)
    print(f'Document written to {output_path}')

if __name__ == '__main__':
    main()
