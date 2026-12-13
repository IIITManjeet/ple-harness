#!/usr/bin/env python3
import sys
from docx import Document
from docx.shared import Inches, Pt

def main():
    doc = Document()
    # Header
    doc.add_paragraph("Alleniom Utilities – DER Program Office")
    doc.add_paragraph("4200 Veldmere Boulevard")
    doc.add_paragraph("Halston, Alleron 01HA")
    doc.add_paragraph("Phone: (612) 555-0100")
    doc.add_paragraph()
    doc.add_paragraph("July 13, 2025")
    doc.add_paragraph()
    # Recipient
    doc.add_paragraph("Imogen Strathe")
    doc.add_paragraph("Project Manager")
    doc.add_paragraph("Halbray Community Solar LP")
    doc.add_paragraph("6120 Halbray Road")
    doc.add_paragraph("Kelloway Township, Alleron 07KT")
    doc.add_paragraph()
    # Subject
    doc.add_paragraph("Re: Request for pre‑PTO backfeed for Halbray Field Solar Site 3 (PXA‑2024‑0002)")
    doc.add_paragraph()
    # Salutation
    doc.add_paragraph("Dear Ms. Strathe,")
    doc.add_paragraph()
    # Body
    body = (
        "We have reviewed the records pertaining to Halbray Field Solar Site 3 (Project PXA‑2024‑0002) as of 14 July 2025. "
        "The Interconnection Service Agreement (ISA‑Halbray‑Field‑Site‑3) permits a pre‑PTO backfeed at the customer's request, and the following items have been completed and formally accepted:"
    )
    doc.add_paragraph(body)
    doc.add_paragraph()
    items = [
        "Utility RTU installation and end‑to‑end point‑to‑point test (TCS‑02 §3.6) – accepted 02 July 2025.",
        "POI recloser settings and protection coordination study (DPS‑07 §5.1) – issued 16 June 2025.",
        "POI recloser site acceptance (DPS‑07 §6.2) – accepted in writing 07 July 2025.",
        "Revenue meter RM‑0002 set (ISA) – 08 July 2025.",
        "Inverter CEL checks (ENG‑PRC‑014 §4.1) – completed.",
        "Witness test determination (ENG‑PRC‑014 §4.1) – pending final PTO request."
    ]
    for it in items:
        doc.add_paragraph(it)
    doc.add_paragraph()
    # Add the missing feeder sentence
    doc.add_paragraph("The back‑feed will be energized from feeder ALN‑159.")
    doc.add_paragraph()
    # Regulation paragraph
    doc.add_paragraph(
        "The only outstanding regulatory requirement is the final electrical inspection required by Kelloway Township Permit EP‑25‑0418. "
        "The inspection is booked for 24 July 2025, and the permit explicitly states that no permitted work shall be energized before final approval."
    )
    doc.add_paragraph()
    # Conclusion
    doc.add_paragraph(
        "Therefore, provided the final inspection is completed successfully and a final approval is issued, we can schedule the pre‑PTO backfeed on 29 July 2025 as you requested. No other technical or procedural holds are identified in the current commissioning records."
    )
    doc.add_paragraph()
    doc.add_paragraph(
        "If the final inspection does not result in approval, the backfeed must be deferred until any deficiencies are corrected and a final approval is obtained. Please notify us promptly of the inspection outcome so we can arrange the switching order with Distribution Operations."
    )
    doc.add_paragraph()
    doc.add_paragraph("Please let us know if you have any questions.")
    doc.add_paragraph()
    doc.add_paragraph("Sincerely,")
    doc.add_paragraph()
    doc.add_paragraph("S. Rennick, P.Eng.")
    doc.add_paragraph("Commissioning Engineer")
    doc.add_paragraph("Alleniom Utilities")
    # Save
    doc.save('/filesystem/Halbray_Backfeed_Reply.docx')

if __name__ == '__main__':
    main()
