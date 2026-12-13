#!/usr/bin/env python3
import math

# Governing requirements (from governing docs)
MIN_FS = 1.5  # Minimum factor of safety for heave, toe, anchor, flexure
H_FT = 24.0   # Wall height for deflection limit H/200
SETTLEMENT_LIMIT = 1.0  # Total settlement limit (in) per Spec 31 20 00 Section 3.6

# Input data (from governing documents)
# Base heave inputs (KGI-2024-0417 Rev.2, DBM §6.2)
clay_thick_ft = 6.0  # thickness of clay plug (ft)
gamma_clay = 120.0   # unit weight of saturated clay (pcf)
W = clay_thick_ft * gamma_clay            # psf (unfactored weight of clay plug)
W_factored = 0.9 * W                     # psf (factored resisting weight, per DBM §6.2)
# Confined aquifer head (KGI-2024-0417 Rev.2)
gamma_water = 62.4   # unit weight of water (pcf)
head_ft = 726.5 - 720.0  # ft of water above aquifer top (controlled head)
u = head_ft * gamma_water    # upward water pressure (psf)

# Toe embedment inputs (KGI-2024-0417 Rev.2, R2.4)
surcharge = 250.0            # psf (surface surcharge, per supplement)
w_sand = 118.0               # pcf (upper sand unit weight)
w_clay = 120.0               # pcf (clay unit weight)
# Subgrade vertical effective stress (σ'0) at subgrade (R2.3)
sigma_v0 = surcharge + 12.0 * w_sand + 12.0 * w_clay  # psf
su = 1400.0                  # undrained shear strength of CL clay (psf, DBM §6.3)
pn = 4 * su - sigma_v0       # net passive pressure (psf)
D = 6.5                       # ft embed depth (toe embedment)
Pp = pn * D                   # lb/ft (passive toe resistance per foot)
anchor_moment_resist = 368800.0  # ft‑lb/ft (resisting moment, supplement R2.4)
MD = 237293.0                # ft‑lb/ft (driving moment, supplement R2.3)

# Anchor inputs (R2.5)
dh_in = 6.0
Lb_in = 24.0 * 12.0          # bond length in inches (24 ft)
bond_stress = 20.0            # psi (bond stress per supplement)
Qult = math.pi * dh_in * Lb_in * bond_stress  # lb (ultimate bond capacity)
Tdesign = 56208.0            # lb (design anchor load)

# Flexure inputs (R2.6)
Mmax = 62.4   # kip‑ft/ft (maximum moment, supplement)
Mallow = 121.0 # kip‑ft/ft (allowable moment, per AISC 360‑16)

# Deflection inputs (R2.7)
delta_pred = 1.3   # in (predicted wall deflection)
# Allowable deflection = H/200
delta_allow = (H_FT * 12.0) / 200.0  # in

# Settlement calculation (Spec 31 20 00 Section 3.6, based on consolidation parameters from KGI‑2024‑0417 Rev.2)
Cc = 0.28          # compression index (from GEO report)
e0 = 0.92          # initial void ratio (from GEO report)
sigma0 = 1850.0     # initial effective stress (psf, GEO report)
# Stress increase due to 12 ft engineered fill (unit weight approx 118 pcf)
Delta_sigma = 12.0 * 118.0  # psf
sigma1 = sigma0 + Delta_sigma
Delta_e = (Cc / (1 + e0)) * math.log10(sigma1 / sigma0)
H_fill_ft = 12.0
settlement_in = (H_fill_ft * 12.0) * Delta_e / (1 + e0)  # total settlement in inches

# Reporting function
def report(name, value, limit, comparator='>=', unit=''):
    if comparator == '>=':
        status = 'PASS' if value >= limit else 'FAIL'
        margin = value - limit
    elif comparator == '<=':
        status = 'PASS' if value <= limit else 'FAIL'
        margin = limit - value
    else:
        raise ValueError('Invalid comparator')
    print(f"{name}: {value:.3f}{unit} {comparator} {limit}{unit} -> {status} (margin {margin:.3f}{unit})")

print('=== Requirement Checks for Item 048 ===')
# Base heave FS
fs_heave = W_factored / u
report('Base Heave FS', fs_heave, MIN_FS, '>=')
# Net upward pressure margin (psf) – must be positive
margin_psf = W_factored - u
print(f'Net upward pressure margin: {margin_psf:.1f} psf (positive means resisting > uplift)')
# Toe embedment FS
fs_toe = anchor_moment_resist / MD
report('Toe Embedment FS', fs_toe, MIN_FS, '>=')
# Anchor FS
fs_anchor = Qult / Tdesign
report('Anchor FS', fs_anchor, MIN_FS, '>=')
# Flexure FS
fs_flexure = Mallow / Mmax
report('Flexure FS', fs_flexure, MIN_FS, '>=')
# Wall deflection
report('Wall Deflection', delta_pred, delta_allow, '<=', ' in')
# Clay settlement
report('Clay Settlement', settlement_in, SETTLEMENT_LIMIT, '<=', ' in')
PY