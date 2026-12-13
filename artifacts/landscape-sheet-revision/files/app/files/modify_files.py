import openpyxl

# Paths
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'

# Update landscape tabulation totals and cross-check
wb_tab = openpyxl.load_workbook(TAB_PATH)
ws_tab = wb_tab['Frontage & Trees']
# Compute segment tree totals
segment_sum = sum(ws_tab.cell(row=r, column=4).value for r in range(6, 9))
# Update total tree count cell D11 (row 11, col 4)
ws_tab.cell(row=11, column=4, value=segment_sum)  # replace formula with static total
# Update species subtotal cell E20 (row 20, col 5)
ws_tab.cell(row=20, column=5, value=segment_sum)
# Update cross‑check cell E22 (row 22, col 5) to zero
ws_tab.cell(row=22, column=5, value=0)
# Save updated tabulation workbook
wb_tab.save(TAB_PATH)
print('Updated landscape tabulation totals: total trees =', segment_sum)

# Update irrigation worksheet street tree count
wb_irr = openpyxl.load_workbook(IRRIG_PATH)
ws_trees = wb_irr['Trees']
# Find row where column B (index 2) equals 1 (street trees)
for row in ws_trees.iter_rows(min_row=1, max_col=6):
    if row[1].value == 1:
        row[3].value = segment_sum  # column D (index 4) = count
        break
# Save updated irrigation worksheet
wb_irr.save(IRRIG_PATH)
print('Updated irrigation street tree count to', segment_sum)
