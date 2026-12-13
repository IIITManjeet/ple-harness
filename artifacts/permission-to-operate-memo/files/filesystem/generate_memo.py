import sys
from docx import Document
from docx.shared import Pt

def create_memo(path):
    doc = Document()
    # Title
    doc.add_heading('Memorandum', level=1)
    # To/From/Date
    p = doc.add_paragraph()
    p.add_run('To: Lena Kovalchuk, System Operations Center').bold = True
    p = doc.add_paragraph()
    p.add_run('From: Marcus Deele, P.E., SCADA/EMS Engineering, Alleniom Utilities').bold = True
    p = doc.add_paragraph()
    p.add_run('Date: 07/14/2025').bold = True
    p = doc.add_paragraph()
    p.add_run('Subject: Permission to Operate determination for Corwyn Office Complex PV (PXA-2023-0629)').bold = True
    doc.add_paragraph()
    # Body
    doc.add_paragraph('Based on the record as of 07/14/2025, the following items have been reviewed and are satisfied:')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('Interconnection Service Agreement executed (ISA-Corwyn-Office-Complex, 09/12/2024).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('Utility RTU installed and end‑to‑end point‑to‑point test accepted (TCS‑02 §3.6, 07/08/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('RTU points valid at SCADA (TCS‑02 §6, 07/08/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('POI recloser settings and protection coordination study issued (DPS‑07 §5.1, 06/18/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('DER‑side protection review completed (DPS‑07 §4.3, 06/18/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('POI recloser site acceptance complete (DPS‑07 §6.2, 07/08/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('Revenue meter set and tested (ISA, 07/08/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('Inverter CEL check and certificate of conformance present (ENG‑PRC‑014 §4.1, CEL‑2025‑Q2).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('Witness test performed and passed (ENG‑PRC‑014 §4.2, 07/08/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('Telemetry live at SOC (TCS‑02 §5, 07/08/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('Final permit approval (WEP‑25‑0317, 07/02/2025).')
    bullet = doc.add_paragraph(style='List Bullet')
    bullet.add_run('Construction completed (06/27/2025).')
    # No outstanding hold entries in the SOC PTO‑Hold Log.
    doc.add_paragraph('No outstanding items remain that would prevent issuance of Permission to Operate.')
    doc.add_paragraph('Accordingly, Permission to Operate can be issued on 08/04/2025 as requested.')
    doc.add_paragraph('Prepared by:')
    doc.add_paragraph('___________________________')
    doc.add_paragraph('Marcus Deele, P.E.')
    doc.add_paragraph('SCADA/EMS Engineering')
    doc.save(path)

if __name__ == '__main__':
    create_memo('/filesystem/Corwyn_PTO_Memo.docx')
