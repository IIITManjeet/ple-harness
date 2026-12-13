import zipfile
import re
import xml.etree.ElementTree as ET
import sys

def extract_text_from_docx(path):
    try:
        with zipfile.ZipFile(path) as docx:
            with docx.open('word/document.xml') as f:
                xml = f.read()
        # parse XML
        tree = ET.fromstring(xml)
        # Namespace handling
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        texts = []
        for node in tree.iterfind('.//w:t', ns):
            if node.text:
                texts.append(node.text)
        return ' '.join(texts)
    except Exception as e:
        return ''

def find_number(pattern, text):
    # Find first occurrence of a float number after a pattern
    match = re.search(pattern + r'\s*([0-9]+(?:\.[0-9]+)?)', text, re.IGNORECASE)
    if match:
        return float(match.group(1))
    return None

def main():
    memo_path = '/filesystem/Memo_to_Callaway_Spillway_2026-10-31.docx'
    memo_text = extract_text_from_docx(memo_path)
    if not memo_text:
        print('ERROR: Could not extract memo text')
        sys.exit(1)

    # Expected governing values (from documents)
    expected = {
        'crest_elev': 2858.50,      # ft, Sheet C-9 Detail 4
        'wsel_elev': 2857.91,       # ft, Master Drainage Study Table 4-1
        'berm_top': 2859.20,        # ft, Sheet C-9
        'freeboard_min': 1.00,      # ft, General Note Sheet C-9
        'spillway_len': 20.0,       # ft, Sheet C-9 Detail
        'spillway_wid': 6.0,        # ft, Sheet C-9 Detail
        'apron_len': 15.0,          # ft, Sheet C-9 Apron
        'apron_wid': 20.0,          # ft, Sheet C-9 Apron
        'detention_alloc': 6.40,    # ac-ft, Master Drainage Study Table 4-1 Phase 3
        'velocity_limit': 15.0,     # fps, CCRFCD Manual Table 800
        'outfall_cap': 78.0,       # cfs, Master Drainage Study Section 5
        'phase2_comment_file': 'CC-PW_1stReview_Comments_10092026.pdf'
    }

    # Extract values from memo text
    extracted = {}
    extracted['crest_elev'] = find_number(r'crest elevation[:]?\s*', memo_text)
    extracted['wsel_elev'] = find_number(r'WSEL|water surface elevation\s*[:]?\s*', memo_text)
    extracted['berm_top'] = find_number(r'top-of-berm elevation\s*[:]?\s*', memo_text)
    extracted['spillway_len'] = find_number(r'length along berm\s*[:]?\s*', memo_text)
    extracted['spillway_wid'] = find_number(r'width \(across flow\)\s*[:]?\s*', memo_text)
    extracted['apron_len'] = find_number(r'apron dimensions\s*[:]?\s*', memo_text)
    # apron width is second number after x
    if extracted['apron_len']:
        # look for "15 ft (length) × 20 ft (width)"
        m = re.search(r'apron dimensions\s*[:]?\s*([0-9]+)\s*ft\s*×\s*([0-9]+)\s*ft', memo_text, re.IGNORECASE)
        if m:
            extracted['apron_len'] = float(m.group(1))
            extracted['apron_wid'] = float(m.group(2))
    extracted['detention_alloc'] = find_number(r'Phase 3 allocated detention volume\s*[:]?\s*', memo_text)
    extracted['velocity'] = find_number(r'maximum pipe velocity\s*[:]?\s*', memo_text)
    extracted['outfall_cap'] = find_number(r'maximum permitted 100-year peak discharge cap of Q100 \u2264\s*', memo_text)
    # Phase 2 comment reference
    phase2_ref_present = expected['phase2_comment_file'] in memo_text

    # Compute derived values
    freeboard = None
    if extracted['berm_top'] is not None and extracted['wsel_elev'] is not None:
        freeboard = extracted['berm_top'] - extracted['wsel_elev']

    # Perform checks
    def check(name, actual, expected_val, tolerance=1e-6):
        if actual is None:
            print(f"{name} check: FAIL (value not found in memo)")
            return
        diff = actual - expected_val
        status = 'PASS' if abs(diff) <= tolerance else 'FAIL'
        print(f"{name} check: {status} (memo={actual:.3f}, expected={expected_val:.3f}, diff={diff:.3f})")

    # Individual checks
    check('Crest elevation', extracted['crest_elev'], expected['crest_elev'])
    check('WSEL elevation', extracted['wsel_elev'], expected['wsel_elev'])
    check('Berm top elevation', extracted['berm_top'], expected['berm_top'])
    # Freeboard >= min
    if freeboard is not None:
        diff = freeboard - expected['freeboard_min']
        status = 'PASS' if diff >= -1e-6 else 'FAIL'
        print(f"Freeboard check: {status} (calc={freeboard:.3f} ft, min={expected['freeboard_min']:.3f} ft, excess={diff:.3f} ft)")
    else:
        print('Freeboard check: FAIL (could not compute)')
    check('Spillway length', extracted['spillway_len'], expected['spillway_len'])
    check('Spillway width', extracted['spillway_wid'], expected['spillway_wid'])
    check('Apron length', extracted.get('apron_len'), expected['apron_len'])
    check('Apron width', extracted.get('apron_wid'), expected['apron_wid'])
    check('Detention allocation', extracted['detention_alloc'], expected['detention_alloc'])
    check('Maximum pipe velocity', extracted['velocity'], expected['velocity_limit'])
    check('Outfall discharge cap', extracted['outfall_cap'], expected['outfall_cap'])
    # Phase 2 comment reference
    print(f"Phase 2 comments reference check: {'PASS' if phase2_ref_present else 'FAIL'} (found file name in memo)" )

if __name__ == '__main__':
    main()
