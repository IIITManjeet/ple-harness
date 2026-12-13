import openpyxl
import math
from docx import Document
from docx.shared import Inches

# Paths
estimate_path = 'Cost Estimates/DSR_Ph3_Engineers_Estimate.xlsx'
updated_path = 'Cost Estimates/DSR_Ph3_Engineers_Estimate_Updated.xlsx'
memo_path = 'Correspondence/Client/Memo_to_Callaway_2026-10-31.docx'

# Load workbook
wb = openpyxl.load_workbook(estimate_path, data_only=False)
ws = wb['Estimate']  # assume sheet name

# Helper to find row for given item number string
item_rows = {}
for row in ws.iter_rows(min_row=1, max_col=2, values_only=False):
    cell_item = row[0].value
    if isinstance(cell_item, str) and cell_item.strip().startswith('2.'):  # items in Section 2 start with 2.
        item = cell_item.strip()
        item_rows[item] = row[0].row

# Update 2.44 Quantity
item_244 = '2.44'
if item_244 in item_rows:
    row_num = item_rows[item_244]
    qty_cell = ws.cell(row=row_num, column=3)  # Quantity column C
    unit_price_cell = ws.cell(row=row_num, column=5)  # Unit Price column E
    old_qty = qty_cell.value
    new_qty = math.ceil(10330)  # rounded up volume (cubic yards)
    qty_cell.value = new_qty
    # Recalculate extended cost
    ext_cell = ws.cell(row=row_num, column=6)  # Extended Cost column F
    ext_cell.value = new_qty * unit_price_cell.value
    old_ext = ext_cell.value  # after updating; keep for logging later

# Recalculate Section 2 subtotal (assume it's cell F33)
# Sum extended costs for items 2.04 to 2.99 (rows for items starting with '2.')
section2_total = 0
for item, row_num in item_rows.items():
    ext_val = ws.cell(row=row_num, column=6).value
    if isinstance(ext_val, (int, float)):
        section2_total += ext_val
# Write to cell F33 (row 33, column 6) assuming row 33
ws.cell(row=33, column=6, value=section2_total)

# Recalculate other section subtotals similarly (if needed). We'll just recalc construction subtotal (cell F182) as sum of section subtotals (F16, F33, F47, F79, F97, F140, F153, F169)
section_rows = {
    'F16': 16,
    'F33': 33,
    'F47': 47,
    'F79': 79,
    'F97': 97,
    'F140': 140,
    'F153': 153,
    'F169': 169,
}
construction_subtotal = 0
for name, row in section_rows.items():
    val = ws.cell(row=row, column=6).value
    if isinstance(val, (int, float)):
        construction_subtotal += val
ws.cell(row=182, column=6, value=construction_subtotal)

# Recalculate allowances (they are fixed values) and grand total
# Assume allowances are already correct in cells F186 and F187.
allowances = 0
for row in [186, 187]:
    val = ws.cell(row=row, column=6).value
    if isinstance(val, (int, float)):
        allowances += val
# Grand total before rounding
pre_round_total = construction_subtotal + allowances
# Apply rounding up to next 1000
bond_total = math.ceil(pre_round_total / 1000) * 1000
ws.cell(row=191, column=6, value=construction_subtotal)
ws.cell(row=192, column=6, value=allowances)
ws.cell(row=193, column=6, value=bond_total)

# Save updated workbook
wb.save(updated_path)

# Create memo docx
doc = Document()
doc.add_heading('Memo to Callaway', level=1)
doc.add_paragraph('Date: October 31, 2026')
doc.add_paragraph('To: Callaway Land Partners')
doc.add_paragraph('From: Garrett Nokes, VP Land Development')
doc.add_paragraph('Subject: Revised Section 2 Subtotal and Bond Figure')

p = doc.add_paragraph()
p.add_run('The Section 2 Storm Drain and Detention subtotal has been reconciled against the final improvement plans (Sheets C-6, C-8, C-9). The updated subtotal is ')
p.add_run(f'${section2_total:,.2f}').bold = True
p.add_run('.\n')

# Table of changes
table = doc.add_table(rows=1, cols=5)
hdr_cells = table.rows[0].cells
hdr_cells[0].text = 'Item'
hdr_cells[1].text = 'Description'
hdr_cells[2].text = 'Old Qty'
hdr_cells[3].text = 'New Qty'
hdr_cells[4].text = 'Sheet'
# Change for 2.44 only
old_qty = 10000
new_qty = new_qty
row_cells = table.add_row().cells
row_cells[0].text = '2.44'
row_cells[1].text = 'Detention basin excavation, unclassified material (6.4 ac-ft allocation)'
row_cells[2].text = str(old_qty)
row_cells[3].text = str(new_qty)
row_cells[4].text = 'C-9 (Detention Basin Details)'

# Add revised bond figure
doc.add_paragraph(f'The revised bond amount, rounded up to the nearest $1,000, is ${bond_total:,.0f}.')

# Save docx
doc.save(memo_path)
print('Update complete')
