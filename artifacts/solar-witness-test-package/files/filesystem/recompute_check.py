#!/usr/bin/env python3
import sys
from pathlib import Path

# Load required libraries
try:
    import openpyxl
except Exception as e:
    sys.exit(f"Missing library openpyxl: {e}")

# Paths
BASE = Path('.')
CEL_PATH = BASE / 'Standards' / 'CEL-2025-Q2_Certified_Equipment_List.xlsx'

# Load CEL inverter models (assume sheet named 'Inverters')
try:
    wb = openpyxl.load_workbook(CEL_PATH, data_only=True, read_only=True)
    ws = wb['Inverters']
except Exception as e:
    sys.exit(f"Error loading CEL: {e}")

cel_models = set()
for row in ws.iter_rows(min_row=2, values_only=True):
    # Expected columns: Manufacturer, Model, ...
    if row[1]:
        model = str(row[1]).strip()
        cel_models.add(model)

# Define array data (derived from commissioning checklists)
arrays = [
    {"name": "Cravenwood High School Array", "model": "SM-215K-3P"},
    {"name": "Darnwick Elementary School Array", "model": "Arvexa PV-750"},
    {"name": "Holcott Public Library Array", "model": "Selvix SV-720"},
    {"name": "Lockmere Middle School Array", "model": "TE-180K"},
    {"name": "Marden Falls Water Reclamation Facility Array", "model": "SM-245K-3P"},
    {"name": "Tresbay Community Center Array", "model": "VX-140C"},
]

print("Re‑computing waiver eligibility based on CEL-2025-Q2")
print("Array Name | Inverter Model | Listed on CEL | Waiver Eligible")
print("-" * 70)
for arr in arrays:
    listed = arr['model'] in cel_models
    waiver = listed  # waiver eligible if listed
    print(f"{arr['name']:<45} | {arr['model']:<15} | {'Yes' if listed else 'No ':<13} | {'Yes' if waiver else 'No'}")
PY