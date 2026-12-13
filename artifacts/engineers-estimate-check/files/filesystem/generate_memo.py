#!/usr/bin/env python3
import sys
from docx import Document
from docx.shared import Inches

def main():
    doc = Document()
    # Header
    doc.add_heading('Memo to Callaway', level=1)
    # Date line
    doc.add_paragraph('Date: October 31, 2026')
    doc.add_paragraph('To: Callaway Land Partners')
    doc.add_paragraph('From: Max Braddock, Project Manager, Sundial Engineering & Survey')
    doc.add_paragraph('Subject: Revised Section 2 Subtotal and Bond Figure for Phase 3 Estimate')
    doc.add_paragraph('\n')
    # Section 2 Subtotal
    doc.add_paragraph('Corrected Section 2 – Storm Drain and Detention Subtotal: $1,276,934')
    # Table of changes
    doc.add_heading('Item Changes', level=2)
    table = doc.add_table(rows=1, cols=5)
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = 'Item No.'
    hdr_cells[1].text = 'Description'
    hdr_cells[2].text = 'Quantity (Updated)'
    hdr_cells[3].text = 'Unit Price'
    hdr_cells[4].text = 'Sheet Reference'
    # Data rows
    items = [
        ('2.04', '36‑inch RCP, Class III, in trench (S‑1 to S‑5)', '870 LF', '$172', 'C‑8 – Pipe Schedule (R1‑R4)'),
        ('2.06', '48‑inch RCP, Class III, in trench (S‑5 to S‑8)', '687 LF', '$258', 'C‑8 – Pipe Schedule (R5‑R7)'),
        ('2.08', '60‑inch RCP, Class III, in trench (S‑8 to S‑14 and Line B)', '1,334 LF', '$372', 'C‑8 – Pipe Schedule (R8‑R14)'),
        ('2.30', 'Catch basin, Type A, standard curb inlet, depth ≤ 6 ft', '12 EA', '$4,850', 'C‑8 – Storm Drain Structures'),
        ('2.34', 'Drop inlet, area drain', '2 EA', '$3,900', 'C‑8 – Storm Drain Structures'),
        ('2.35', 'Storm drain manhole, 48‑inch dia., depth ≤ 8 ft', '14 EA', '$6,400', 'C‑8 – Storm Drain Structures'),
        ('2.39', 'Junction structure, cast‑in‑place, sized per plan', '60 CY', '$1,150', 'C‑8 – Junction Losses'),
        ('2.40', 'Headwall, cast‑in‑place, up to 48‑inch pipe', '2 EA', '$5,400', 'C‑8 – Storm Drain Structures'),
        ('2.42', 'Riprap, D50 = 12 in., on filter fabric', '500 SY', '$86', 'C‑8 – Storm Drain Structures'),
        ('2.44', 'Detention basin excavation, unclassified material (6.4 ac‑ft allocation)', '10,000 CY', '$9.75', 'C‑9 – Detention Basin Details'),
        ('2.45', 'Detention basin outlet structure, per plan', '1 LS', '$28,000', 'C‑9 – Detention Basin Details'),
        ('2.46', 'Detention basin fencing, 6‑ft chain link with 3‑strand barbed', '1,400 LF', '$34', 'C‑9 – Detention Basin Details'),
        ('2.99', 'Field connections to Phase 2 storm outfall structure and adjustments', '1 LS', '$2,300', 'C‑8 – Storm Drain Structures')
    ]
    for it in items:
        row_cells = table.add_row().cells
        for i, val in enumerate(it):
            row_cells[i].text = val
    doc.add_paragraph('\n')
    doc.add_paragraph('Revised Bond Figure (rounded up to the next $1,000 per Schedule Sec. 12.02): $5,357,000')
    doc.add_paragraph('\nSincerely,')
    doc.add_paragraph('Max Braddock')
    doc.add_paragraph('Project Manager')
    doc.add_paragraph('Sundial Engineering & Survey')
    # Save
    doc.save('/Correspondence/Client/Memo_to_Callaway_2026-10-31.docx')

if __name__ == '__main__':
    main()
