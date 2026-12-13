import openpyxl
from docx import Document

EST_ORIG = 'Cost Estimates/DSR_Ph3_Engineers_Estimate.xlsx'
EST_UPDATED = 'Cost Estimates/DSR_Ph3_Engineers_Estimate_Updated.xlsx'
MEMO_PATH = 'Correspondence/Client/Memo_to_Callaway_2026-10-31.docx'

# Load both workbooks (original for old values, updated for new values)
wb_old = openpyxl.load_workbook(EST_ORIG, data_only=True)
wb_new = openpyxl.load_workbook(EST_UPDATED, data_only=True)
ws_old = wb_old['Estimate']
ws_new = wb_new['Estimate']

# Mapping of Section 2 item numbers to sheet reference
item_sheet = {
    '2.04': 'C-8',
    '2.06': 'C-8',
    '2.08': 'C-8',
    '2.30': 'C-8',
    '2.34': 'C-8',
    '2.35': 'C-8',
    '2.39': 'C-8',
    '2.40': 'C-8',
    '2.42': 'C-8',
    '2.44': 'C-9',
    '2.45': 'C-9',
    '2.46': 'C-9',
    '2.99': 'C-8',
}

# Helper to locate row for a given item code in a sheet
def find_row(ws, code):
    for row in ws.iter_rows(min_row=1, max_col=2):
        cell = row[0]
        if isinstance(cell.value, str) and cell.value.strip().startswith(code):
            return cell.row
    return None

# Gather data for each item
rows_data = []
for code in sorted(item_sheet.keys()):
    old_row = find_row(ws_old, code)
    new_row = find_row(ws_new, code)
    old_qty = ws_old.cell(row=old_row, column=3).value if old_row else None
    new_qty = ws_new.cell(row=new_row, column=3).value if new_row else None
    # Unit price may be unchanged; get from new sheet (same as old if unchanged)
    unit_price = ws_new.cell(row=new_row, column=5).value if new_row else None
    rows_data.append({
        'code': code,
        'description': ws_new.cell(row=new_row, column=2).value,
        'old_qty': old_qty,
        'new_qty': new_qty,
        'unit_price': unit_price,
        'sheet': item_sheet[code]
    })

# Totals for memo
section2_subtotal = ws_new['F33'].value
bond_total = ws_new['F193'].value

# Build memo document
.doc = Document()
.doc.add_heading('Memo to Callaway', level=1)
.doc.add_paragraph('Date: October 31, 2026')
.doc.add_paragraph('To: Callaway Land Partners')
.doc.add_paragraph('From: Garrett Nokes, VP Land Development')
.doc.add_paragraph('Subject: Revised Section 2 Subtotal and Bond Figure')

p = .doc.add_paragraph()
p.add_run('The Section 2 Storm Drain and Detention subtotal has been reconciled against the final improvement plans (Sheets C‑6, C‑8, C‑9). The updated subtotal is ')
p.add_run(f'${section2_subtotal:,.2f}').bold = True
p.add_run('.\n')

# Table of all Section 2 items
.doc.add_heading('Section 2 Item Changes', level=2)
.table = .doc.add_table(rows=1, cols=6)
.hdr = .table.rows[0].cells
hdr[0].text = 'Item'
hdr[1].text = 'Description'
hdr[2].text = 'Old Qty'
hdr[3].text = 'New Qty'
hdr[4].text = 'Unit Price'
hdr[5].text = 'Sheet'

for rec in rows_data:
    row = .table.add_row().cells
    row[0].text = rec['code']
    row[1].text = rec['description'] if rec['description'] else ''
    row[2].text = str(rec['old_qty']) if rec['old_qty'] is not None else ''
    row[3].text = str(rec['new_qty']) if rec['new_qty'] is not None else ''
    row[4].text = f"${rec['unit_price']:,}" if rec['unit_price'] is not None else ''
    row[5].text = rec['sheet']

# Revised bond figure
p2 = .doc.add_paragraph()
p2.add_run('The revised bond amount, rounded up to the nearest $1,000, is ')
p2.add_run(f'${int(bond_total):,}').bold = True
p2.add_run('.').bold = True

.doc.save(MEMO_PATH)
print('Memo regenerated with full Section 2 table')
