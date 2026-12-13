import subprocess, sys, os

identifiers = [
    "PXA-2024-0002",
    "EP-25-0418",
    "ALN-159",
    "ISA-Halbray-Field-Site-3",
    "RM-0002",
]

# Directories to search (relevant source docs)
search_dirs = [
    "/filesystem/Correspondence",
    "/filesystem/Commissioning",
    "/filesystem/Contracts",
    "/filesystem/Equipment",
    "/filesystem/Standards",
]

# Function to search for identifier in given files
def search_id(id_str):
    # Use grep -R to find any occurrence of the identifier in the search directories.
    try:
        result = subprocess.run(["grep", "-R", "-i", id_str] + search_dirs, capture_output=True, text=True, timeout=30)
        # result.stdout will contain matches lines; count them
        if result.returncode == 0:
            # matches found
            return True, result.stdout.strip().split('\n')[0]  # return first match line
        else:
            return False, None
    except Exception as e:
        return False, None

# Check identifiers in letter and work package as well
letter_path = "/filesystem/Halbray_Backfeed_Reply.docx"
# read_file returns text, but here we just use grep also works on docx binary? It may not find strings; but the docx is zip XML, grep should find.

# Also check work package description via OpenProject API. We'll query via mcp_call.
# We'll write a small JSON to a file for later checking.

# We will just output PASS/FAIL for each identifier in sources.
print("Identifier Check Results:")
all_pass = True
for id_str in identifiers:
    found, line = search_id(id_str)
    if found:
        print(f"PASS: {id_str} found in source (example: {line})")
    else:
        print(f"FAIL: {id_str} NOT found in any source document")
        all_pass = False

if not all_pass:
    sys.exit(1)
else:
    sys.exit(0)
