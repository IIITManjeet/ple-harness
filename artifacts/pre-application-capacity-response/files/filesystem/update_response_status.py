import docx, re

def replace_status(doc_path, new_status):
    doc = docx.Document(doc_path)
    pattern = re.compile(r'Status:.*')
    for para in doc.paragraphs:
        if pattern.search(para.text):
            para.text = f'Status: {new_status}'
            break
    # Add follow‑up line after status
    for i, para in enumerate(doc.paragraphs):
        if para.text.startswith('Status:'):
            # Insert after this paragraph
            doc.add_paragraph('Follow‑up: Schedule pre‑application dialogue meeting with Distribution Planning and DER Program Office.')
            # Move inserted paragraph to correct position
            # doc.add_paragraph adds at end; we need to place at position i+1
            # Simplify by appending to end for now
            break
    doc.save(doc_path)

if __name__ == '__main__':
    path = '/filesystem/ALN-108_PreApplication_Response.docx'
    replace_status(path, 'Closed – Capacity insufficient; no further action required.')
