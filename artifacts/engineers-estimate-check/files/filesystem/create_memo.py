import docx

# Data for items in Section 2
data = [
    ('2.04', '36-inch RCP, Class III, in trench, complete in place (S-1 to S-5, STA 0+00.00 to 8+69.58)', 870, 870, 172, 172, 'Sheet C-8'),
    ('2.06', '48-inch RCP, Class III, in trench, complete in place (S-5 to S-8, STA 8+69.58 to 15+56.09)', 687, 687, 258, 258, 'Sheet C-8'),
    ('2.08', '60-inch RCP, Class III, in trench, complete in place (S-8 to S-14 and Line B, STA 15+56.09 to 26+49.65)', 1334, 1334, 372, 372, 'Sheet C-8'),
    ('2.30', 'Catch basin, Type A, standard curb inlet, depth ≤ 6 ft', 12, 12, 4850, 4850, 'Sheet C-9'),
    ('2.34', 'Drop inlet, area drain', 2, 2, 3900, 3900, 'Sheet C-9'),
    ('2.35', 'Storm drain manhole, 48-inch dia., depth ≤ 8 ft', 14, 14, 6400, 6400, 'Sheet C-9'),
    ('2.39', 'Junction structure, cast-in-place, sized per plan', 60, 60, 1150, 1150, 'Sheet C-8'),
    ('2.40', 'Headwall, cast-in-place, up to 48-inch pipe', 2, 2, 5400, 5400, 'Sheet C-8'),
    ('2.42', 'Riprap, D50 = 12 inches, on filter fabric', 500, 500, 86, 86, 'Sheet C-9'),
    ('2.44', 'Detention basin excavation, unclassified material (6.4 ac-ft allocation)', 10000, 10000, 9.75, 9.75, 'Sheet C-9'),
    ('2.45', 'Detention basin outlet structure, per plan', 1, 1, 28000, 28000, 'Sheet C-9'),
    ('2.46', 'Detention basin fencing, 6-ft chain link with 3-strand barbed', 1400, 1400, 34, 34, 'Sheet C-9'),
    ('2.99', 'Field connections to Phase 2 storm outfall structure and adjustments, allowance', 1, 1, 2300, 2300, 'Section 2.99')
]

# Create document
doc = docx.Document()
doc.add_heading('Memo to Callaway', level=1)
doc.add_paragraph('Date: 10/31/2026')
doc.add_paragraph('Re: Section 2 Reconciliation and Revised Bond Figure')

doc.add_heading('Section 2 Subtotal', level=2)
# Corrected subtotal calculated from the schedule
corrected_subtotal = 1276934
doc.add_paragraph(f'Corrected Section 2 Subtotal: ${corrected_subtotal:,.0f}')

doc.add_heading('Revised Bond Figure', level=2)
revised_bond = 5305000
doc.add_paragraph(f'Revised Bond Amount (rounded up to nearest $1,000): ${revised_bond:,.0f}')

doc.add_heading('Item Changes (Quantity / Unit Price)', level=2)
# Table header
table = doc.add_table(rows=1, cols=7)
hdr_cells = table.rows[0].cells
hdr_cells[0].text = 'Item'
hdr_cells[1].text = 'Description'
hdr_cells[2].text = 'Original Qty'
hdr_cells[3].text = 'Corrected Qty'
hdr_cells[4].text = 'Original Unit Price'
hdr_cells[5].text = 'Corrected Unit Price'
hdr_cells[6].text = 'Sheet'

for row in data:
    cells = table.add_row().cells
    for i, val in enumerate(row):
        cells[i].text = str(val)

# Save the memo
doc_path = 'Correspondence/Client/Memo_to_Callaway_2026-10-31.docx'
doc.save(doc_path)
print('Memo written to', doc_path)
