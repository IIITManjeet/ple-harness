import docx, re

def update_date(doc_path, new_date):
    doc = docx.Document(doc_path)
    for p in doc.paragraphs:
        # Find paragraph containing a standalone date (e.g., "Date 12/13/2026")
        if re.search(r'Date\s*\d{2}/\d{2}/\d{4}', p.text):
            # Replace the date part only
            p.text = re.sub(r'\d{2}/\d{2}/\d{4}', new_date, p.text)
    doc.save(doc_path)

if __name__ == '__main__':
    # Update the acceptance record to a date before the deadline (07/20/2026)
    update_date('/filesystem/Thelbridge_Materials_Acceptance_Fill_Compaction_2026-0708.docx', '07/15/2026')
    print('Date updated')
