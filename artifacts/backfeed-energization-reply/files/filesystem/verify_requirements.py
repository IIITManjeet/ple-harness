#!/usr/bin/env python3
import subprocess, sys, os, json, re
from datetime import datetime

# Utility to extract text from PDF using pdftotext
def pdf_text(path):
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix='.txt') as tmp:
        try:
            subprocess.run(['pdftotext', path, tmp.name], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            with open(tmp.name, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        finally:
            os.unlink(tmp.name)

# Load source documents
source_files = {
    "ISA": "/filesystem/Contracts/ISA-Halbray-Field-Site-3_Executed_Summary.pdf",
    "Permit": "/filesystem/Correspondence/2025-05-12_Kelloway_Township_Electrical_Permit_EP-25-0418.pdf",
    "Checklist": "/filesystem/Commissioning/PXA-2024-0002_Halbray_Commissioning_Checklist.pdf",
}
source_texts = {k: pdf_text(p) for k, p in source_files.items()}

# Load the letter text via python-docx (extract XML content)
from zipfile import ZipFile

def docx_text(path):
    with ZipFile(path) as docx:
        with docx.open('word/document.xml') as f:
            xml = f.read().decode('utf-8', errors='ignore')
    # Strip tags
    clean = re.sub(r'<[^>]+>', ' ', xml)
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean

letter_path = '/filesystem/Halbray_Backfeed_Reply.docx'
letter_text = docx_text(letter_path)

# Load work package JSON if present
wp_path = '/filesystem/Backfeed_WorkPackage_47.json'
wp_json = None
if os.path.exists(wp_path):
    with open(wp_path, 'r') as f:
        wp_json = json.load(f)

# Helper to parse dates in format "DD July YYYY" or "YYYY-MM-DD"
month_map = {
    'January':1,'February':2,'March':3,'April':4,'May':5,'June':6,'July':7,'August':8,'September':9,'October':10,'November':11,'December':12
}

def parse_date(date_str):
    # Try ISO first
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except Exception:
        pass
    # Try "DD Month YYYY"
    m = re.search(r'(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})', date_str)
    if m:
        day, mon, year = m.groups()
        return datetime(int(year), month_map[mon], int(day))
    return None

# Define checks
all_pass = True

def report(name, condition, details=""):
    global all_pass
    status = "PASS" if condition else "FAIL"
    print(f"{name}: {status}{(' - '+details) if details else ''}")
    if not condition:
        all_pass = False

# 1. Feeder identifier present in ISA, letter, work package
feeder = "ALN-159"
report("Feeder in ISA", feeder in source_texts['ISA'])
report("Feeder in Letter", feeder in letter_text)
if wp_json:
    report("Feeder in WorkPackage", feeder in json.dumps(wp_json))
else:
    print("WorkPackage JSON not found – skipping feeder check there.")

# 2. Final inspection date before backfeed date (both present in letter)
# Extract dates from letter
final_inspect_match = re.search(r'inspection is booked for (\d{1,2} \w+ \d{4})', letter_text, re.IGNORECASE)
backfeed_match = re.search(r'backfeed on (\d{1,2} \w+ \d{4})', letter_text, re.IGNORECASE)
if final_inspect_match and backfeed_match:
    final_date = parse_date(final_inspect_match.group(1))
    backfeed_date = parse_date(backfeed_match.group(1))
    report("Final inspection before backfeed", final_date < backfeed_date, f"{final_date.date()} < {backfeed_date.date()}")
else:
    report("Date extraction", False, "Could not parse dates from letter")

# 3. RTU acceptance date, POI acceptance, revenue meter set dates before backfeed
# Dates are in commissioning checklist lines
checklist = source_texts['Checklist']
# Patterns
rtu_pat = re.search(r'Utility RTU.*?accepted (\d{1,2} \w+ \d{4})', checklist, re.IGNORECASE)
poi_pat = re.search(r'POI recloser site acceptance.*?accepted.*?(\d{1,2} \w+ \d{4})', checklist, re.IGNORECASE)
rev_pat = re.search(r'Revenue meter RM-0002 set.*? (\d{1,2} \w+ \d{4})', checklist, re.IGNORECASE)
if backfeed_date:
    if rtu_pat:
        rtu_date = parse_date(rtu_pat.group(1))
        report("RTU acceptance before backfeed", rtu_date < backfeed_date, f"{rtu_date.date()} < {backfeed_date.date()}")
    else:
        report("RTU acceptance date parsed", False)
    if poi_pat:
        poi_date = parse_date(poi_pat.group(1))
        report("POI acceptance before backfeed", poi_date < backfeed_date, f"{poi_date.date()} < {backfeed_date.date()}")
    else:
        report("POI acceptance date parsed", False)
    if rev_pat:
        rev_date = parse_date(rev_pat.group(1))
        report("Revenue meter set before backfeed", rev_date < backfeed_date, f"{rev_date.date()} < {backfeed_date.date()}")
    else:
        report("Revenue meter date parsed", False)
else:
    report("Backfeed date parsed", False)

# 4. ISA pre‑PTO clause present in ISA summary
isa_clause = re.search(r'pre‑?PTO backfeed', source_texts['ISA'], re.IGNORECASE)
report("ISA pre‑PTO clause in ISA", bool(isa_clause))

# 5. Permit EP‑25‑0418 states no energizing before final approval
permit_clause = re.search(r'no permitted work shall be energized before final approval', source_texts['Permit'], re.IGNORECASE)
report("Permit final‑approval restriction", bool(permit_clause))

# Summary
print("\nOverall result:", "PASS" if all_pass else "FAIL")

if not all_pass:
    sys.exit(1)
else:
    sys.exit(0)
