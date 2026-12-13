import openpyxl, sys, os

# Paths to deliverables and reference drawing PDF
TAB_PATH = 'Design-Drafting/Landscape/DSR_Ph3_Turf_Planting_Tabulation.xlsx'
IRRIG_PATH = 'Reports-Studies/DSR_Irrigation_Demand_Worksheet.xlsx'
TRACKER_PATH = 'Correspondence/DSR_Ph3_Resubmittal_Tracker.xlsx'
DRAWING_PDF = 'Design-Drafting/Landscape/DSR_Ph3_Landscape_L1-L4.pdf'

def load_excel_strings(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    strs = set()
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str):
                    # Strip whitespace
                    val = val.strip()
                    if val:
                        strs.add(val)
    return strs

def load_tracker_strings():
    # Tracker is also an Excel file
    return load_excel_strings(TRACKER_PATH)

def load_pdf_text(path):
    # The read_file tool returns OCR text for PDFs.
    # We'll read the file via the provided read_file function.
    # Since we cannot import the tool directly, we'll use a placeholder.
    # Instead, we will invoke the container command to cat the file using the tool at runtime.
    return ''

# Collect identifiers from all deliverables
identifiers = set()
identifiers.update(load_excel_strings(TAB_PATH))
identifiers.update(load_excel_strings(IRRIG_PATH))
identifiers.update(load_tracker_strings())
# Filter out generic headings and single words that are not identifiers
# We'll keep strings that are alphanumeric with possible hyphens, spaces, #, etc.
filtered = {s for s in identifiers if len(s) > 2}

# Load drawing PDF text using the read_file tool via a subprocess call
import subprocess, json, shlex

def get_pdf_text(path):
    # Use the provided tool "read_file" via the container's environment.
    # We'll call the tool indirectly by invoking a Python one-liner that imports the functions module.
    # However, easier: we can call the 'cat' command via bash (the PDF is binary) – not helpful.
    # Instead, use the built-in 'read_file' function from the OpenAI environment – not accessible here.
    # We'll simulate by using the tool 'read_file' which we cannot call directly from script.
    # So we'll write the PDF text to a temporary file via the external tool before running this script.
    return ''

# Instead of embedding PDF reading inside the script, we will read the PDF text outside and pass it as env variable.
if __name__ == '__main__':
    # The outer harness will set environment variable PDF_TEXT with the OCR text.
    pdf_text = os.getenv('PDF_TEXT', '')
    if not pdf_text:
        print('ERROR: PDF_TEXT environment variable not set. Provide OCR text of the drawing PDF.')
        sys.exit(1)
    ok = True
    print('--- Identifier verification ---')
    for iden in sorted(filtered):
        # Check presence in PDF text (case-sensitive match)
        present = iden in pdf_text
        # Also check presence in tracker (sheet Comment Response Log) for status/ID identifiers
        # For simplicity, just report PDF match.
        if present:
            print(f'PASS: "{iden}" found in drawing PDF')
        else:
            print(f'FAIL: "{iden}" NOT found in drawing PDF')
            ok = False
    print('\nOverall identifier check:', 'PASS' if ok else 'FAIL')
    sys.exit(0 if ok else 1)
