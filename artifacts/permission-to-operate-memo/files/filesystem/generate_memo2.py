import os
from docx import Document

def create_memo(path):
    doc = Document()
    # Title
    doc.add_heading('Memorandum', level=1)
    # Header fields
    p = doc.add_paragraph()
    p.add_run('To: Lena Kovalchuk, System Operations Center').bold = True
    p = doc.add_paragraph()
    p.add_run('From: DER Program Office, Alleniom Utilities').bold = True
    p = doc.add_paragraph()
    p.add_run('Date: 08/04/2025').bold = True
    p = doc.add_paragraph()
    p.add_run('Subject: Permission to Operate determination for Corwyn Office Complex PV (PXA-2023-0629)').bold = True
    doc.add_paragraph()
    # Body
    doc.add_paragraph('Based on the record as of 07/14/2025, the following items have been reviewed and are satisfied:')
    items = [
        'Interconnection Service Agreement executed (ISA-Corwyn-Office-Complex, 09/12/2024).',
        'Utility RTU installed and end‑to‑end point‑to‑point test accepted (TCS‑02 §3.6, 07/08/2025).',
        'RTU points valid at SCADA (TCS‑02 §6, 07/08/2025).',
        'POI recloser settings and protection coordination study issued (DPS‑07 §5.1, 06/18/2025).',
        'DER‑side protection review completed (DPS‑07 §4.3, 06/18/2025).',
        'POI recloser site acceptance complete (DPS‑07 §6.2, 07/08/2025).',
        'Revenue meter set and tested (ISA, 07/08/2025).',
        'Inverter CEL check and certificate of conformance present (ENG‑PRC‑014 §4.1, CEL‑2025‑Q2).',
        'Witness test performed and passed (ENG‑PRC‑014 §4.2, 07/08/2025).',
        'Telemetry live at SOC (TCS‑02 §5, 07/08/2025).',
        'Final permit approval (WEP‑25‑0317, 07/02/2025).',
        'Construction completed (06/27/2025).'
    ]
    for it in items:
        para = doc.add_paragraph(style='List Bullet')
        para.add_run(it)
    doc.add_paragraph('No outstanding items remain that would prevent issuance of Permission to Operate.')
    doc.add_paragraph('Accordingly, Permission to Operate can be issued on 08/04/2025 as requested.')
    doc.add_paragraph('Prepared by:')
    doc.add_paragraph('___________________________')
    doc.add_paragraph('Lena Kovalchuk')
    doc.add_paragraph('SOC Shift Supervisor')
    doc.add_paragraph('Reviewed and approved by:')
    doc.add_paragraph('___________________________')
    doc.add_paragraph('Name, P.E.')
    doc.add_paragraph('Engineering Reviewer')
    doc.save(path)

if __name__ == '__main__':
    create_memo('/filesystem/Corwyn_PTO_Memo.docx')
