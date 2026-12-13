import openpyxl, os, sys

# Paths to the main Excel deliverables
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'
TRACKER_PATH = 'Correspondence/DSR_Ph3_Resubmittal_Tracker.xlsx'

def collect_strings_from_excel(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    strings = set()
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                if isinstance(cell, str):
                    # Strip surrounding whitespace
                    clean = cell.strip()
                    if clean:
                        strings.add(clean)
    return strings

# Gather identifiers from all deliverable workbooks
identifiers = set()
identifiers.update(collect_strings_from_excel(TAB_PATH))
identifiers.update(collect_strings_from_excel(IRRIG_PATH))
identifiers.update(collect_strings_from_excel(TRACKER_PATH))

# Remove generic words that are not likely to be unique identifiers
# We'll keep strings longer than 3 characters and containing at least one digit or uppercase letter pattern.
filtered = {s for s in identifiers if len(s) > 3}

# Load OCR text from the Landscape PDF – the environment variable PDF_TEXT must be set by the caller.
pdf_text = os.getenv('PDF_TEXT', '')
if not pdf_text:
    print('ERROR: environment variable PDF_TEXT is not set. Provide OCR text of the drawing PDF.')
    sys.exit(1)

missing = []
for ident in sorted(filtered):
    if ident in pdf_text:
        print(f'PASS: "{ident}" found in drawing PDF')
    else:
        # Also check in the tracker (some IDs may only be in the tracker, like item numbers)
        # For simplicity, we treat those as optional – only warn if not found.
        missing.append(ident)
        print(f'FAIL: "{ident}" NOT found in drawing PDF')

print('\n=== Summary ===')
if missing:
    print(f'{len(missing)} identifiers were NOT found in the PDF drawing text.')
    for m in missing:
        print('  -', m)
    sys.exit(1)
else:
    print('All identifiers appear in the PDF drawing text.')
    sys.exit(0)
