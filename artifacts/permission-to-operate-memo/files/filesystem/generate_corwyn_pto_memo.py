# generate_corwyn_pto_memo.py
import datetime
from docx import Document
from docx.shared import Pt

# Create document
Doc = Document()

# Header
Doc.add_heading('Alleniom Utilities — System Operations Center', level=0)
Doc.add_paragraph(f'Date: {datetime.date(2025,7,14).isoformat()}')

# Recipient
Doc.add_paragraph('To: Lena Kovalchuk, System Operations Center')
Doc.add_paragraph('From: John Doe, P.E., DER Program Office')
Doc.add_paragraph('Subject: Permission to Operate determination for Corwyn Office Complex PV (PXA-2023-0629)')

Doc.add_paragraph('\n')

# Body
body = (
    "On behalf of the DER Program Office I have reviewed the project record for the Corwyn Office Complex PV "
    "(Application PXA-2023-0629) as of 14 July 2025. The requesting party, Corwyn Realty Partners, has "
    "requested written Permission to Operate (PTO) effective 04 August 2025.\n\n"
    "The following items are required by the DER interconnection standards and the Alleniom Utilities "
    "Commissioning Checklist (CX-CW-01 Rev 2, dated 07/14/2025) and are satisfied: \n"
)
Doc.add_paragraph(body)

# Table of items
items = [
    ('Interconnection Service Agreement', 'ISA-Corwyn-Office-Complex', 'Executed 09/12/2024', 'DIS-01 Rev4 §3.6'),
    ('Utility RTU installed and end‑to‑end point‑to‑point test', 'TCS‑02 §3.6', 'Accepted 07/08/2025', 'TCS‑02 §3.6'),
    ('RTU points valid at SCADA', 'TCS‑02 §6', 'Confirmed 07/08/2025', 'TCS‑02 §6'),
    ('POI recloser settings and protection coordination study', 'DPS‑07 §5.1', 'Issued 06/18/2025', 'DPS‑07 §5.1'),
    ('POI recloser site acceptance (items 1‑7)', 'DPS‑07 §6.2', 'Complete 07/08/2025', 'DPS‑07 §6.2'),
    ('Revenue meter RM‑0629 set and tested', 'ISA', 'Verified 07/08/2025', 'ISA'),
    ('Inverter CEL check', 'ENG‑PRC‑014 §4.1', 'Certificate of Conformance on file (Vexlar VX‑140C, UL 1741‑SB)', 'ENG‑PRC‑014 §4.1'),
    ('Witness test', 'ENG‑PRC‑014 §4.1', 'Held 07/08/2025 (WT‑0629‑01)', 'ENG‑PRC‑014 §4.2'),
    ('AHJ final inspection', 'Permit WEP‑25‑0317', 'Final approval 07/02/2025', 'Permit'),
    ('SOC live telemetry', 'TCS‑02 §5', 'Live telemetry confirmed 07/08/2025', 'TCS‑02 §5'),
]

# Add table
table = Doc.add_table(rows=1, cols=4)
hdr_cells = table.rows[0].cells
hdr_cells[0].text = 'Item'
hdr_cells[1].text = 'Basis / Document'
hdr_cells[2].text = 'Status (as of 07/14/2025)'
hdr_cells[3].text = 'Standard citation'
for item, basis, status, citation in items:
    row_cells = table.add_row().cells
    row_cells[0].text = item
    row_cells[1].text = basis
    row_cells[2].text = status
    row_cells[3].text = citation

Doc.add_paragraph('\n')
# Hold log check
Doc.add_paragraph(
    "The System Operations Center PTO‑Hold Log (SOC_PTO_Hold_Log.xlsx, as of 07/14/2025) contains no entry for the "
    "Corwyn Office Complex PV; therefore no telemetry‑related hold applies (TCS‑02 §5)."
)

Doc.add_paragraph('\n')
# Determination
Doc.add_paragraph(
    "Based on the complete record and the absence of any outstanding condition, Permission to Operate can be "
    "issued for the Corwyn Office Complex PV on the requested date of 04 August 2025."
)

Doc.add_paragraph('\n')
Doc.add_paragraph('Prepared by:')
Doc.add_paragraph('John Doe, P.E.')
Doc.add_paragraph('DER Program Office')
Doc.add_paragraph('Date: 14 July 2025')

# Save
Doc.save('/filesystem/Corwyn_PTO_Memo.docx')
