#!/usr/bin/env python3
import sys
from docx import Document

def get_paragraph_texts(path):
    doc = Document(path)
    return [p.text.strip() for p in doc.paragraphs if p.text.strip()!='']

def main():
    template_path = '/filesystem/Thelbridge_Verification_Memo_TEMPLATE_v2.docx'
    memo_path = '/filesystem/Thelbridge_Verification_Memo_Item048_BlockB.docx'
    tmpl = get_paragraph_texts(template_path)
    memo = get_paragraph_texts(memo_path)
    # Define required fields in order based on template (ignoring placeholders like address line)
    required = [
        'To:',
        'From:',
        'Date:',
        'Subject:',
        '1. PURPOSE',
        '2. DOCUMENTS REVIEWED',
        '3. BASIS OF REVIEW',
        '4. FINDINGS',
        '5. CONCLUSION AND RECOMMENDATION',
        'Name',
        'Title',
        'Thelbridge Project Management Services - Owner\'s Representative',
        'Date'
    ]
    # Check presence and order
    missing = []
    last_index = -1
    for req in required:
        try:
            idx = next(i for i, txt in enumerate(memo) if txt.startswith(req))
            if idx <= last_index:
                missing.append(f'Field "{req}" out of order (found index {idx} after {last_index})')
            else:
                last_index = idx
        except StopIteration:
            missing.append(f'Field "{req}" not found in memo')
    if missing:
        print('Differences found:')
        for m in missing:
            print('- '+m)
    else:
        print('All required fields present and in correct order.')

if __name__ == '__main__':
    main()
