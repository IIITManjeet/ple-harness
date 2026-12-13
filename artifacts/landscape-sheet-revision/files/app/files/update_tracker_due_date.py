import openpyxl, sys, os

# Path to the resubmittal tracker workbook
TRACKER_PATH = 'Correspondence/DSR_Ph3_Resubmittal_Tracker.xlsx'

def load_workbook(path):
    if not os.path.exists(path):
        print(f'Error: file not found {path}')
        sys.exit(1)
    return openpyxl.load_workbook(path)

def update_due_date():
    wb = load_workbook(TRACKER_PATH)
    ws = wb['Comment Response Log']
    # Find row where column A (Item) == 12 (L-4)
    for row in ws.iter_rows(min_row=2, max_col=7):
        if row[0].value == 12:
            # Due Date column is column E (index 4)
            row[4].value = '11/30/2026'
            print('Updated L-4 due date to 11/30/2026')
            break
    else:
        print('L-4 item not found in tracker')
        sys.exit(1)
    wb.save(TRACKER_PATH)

if __name__ == '__main__':
    update_due_date()
