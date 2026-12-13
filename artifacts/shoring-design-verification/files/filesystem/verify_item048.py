#!/usr/bin/env python3
import math

def main():
    # Governing minimum factor of safety
    min_fs = 1.5
    H_ft = 24.0

    # ---- Base Heave Check ----
    # Clay plug thickness (ft) and unit weight (pcf)
    clay_thick_ft = 6.0
    gamma_clay = 120.0  # pcf
    # Unfactored weight of clay plug (psf)
    W = clay_thick_ft * gamma_clay  # psf
    # Factored resisting weight (0.9*W) per DBM §6.2
    W_factored = 0.9 * W
    # Controlled confined head: target at El 726.5 ft, aquifer top El 720 ft
    gamma_w = 62.4  # pcf (unit weight of water)
    delta_h = 726.5 - 720.0  # ft of head above aquifer top
    u = delta_h * gamma_w  # upward water pressure (psf)
    fs_base_heave = W_factored / u

    # ---- Toe Embedment Check ----
    # Overburden stress at subgrade (psf) – surcharge + weight of sand + weight of clay
    surcharge = 250.0  # psf (surface surcharge from design)
    w_sand = 118.0  # pcf for upper sand (12 ft thick)
    w_clay = 120.0  # pcf for clay (12 ft thick)
    sigma_v0 = surcharge + 12.0 * w_sand + 12.0 * w_clay  # total vertical stress at subgrade (psf)
    # Undrained shear strength of clay (psf)
    su = 1400.0
    # Net passive pressure per US Steel method: pn = 4*su - sigma_v0 (psf)
    pn = 4 * su - sigma_v0
    # Embed depth below subgrade (ft)
    D = 6.5
    # Unfactored passive toe resistance per foot of wall (lb/ft)
    Pp = pn * D
    # Moment arm from anchor elevation (El 745.5 ft) to resultant of passive force (mid‑embed at El 722.75 ft)
    zp = 745.5 - 722.75
    MR = Pp * zp  # resisting moment (ft‑lb/ft)
    # Driving moment from lateral loading (provided in supplement Table 2)
    MD = 237293.0  # ft‑lb/ft
    fs_toe = MR / MD

    # ---- Anchor Capacity Check ----
    # Bond capacity calculation: dh = 6 in, bond length = 24 ft, bond stress = 20 psi
    dh_in = 6.0
    Lb_in = 24.0 * 12.0
    tau = 20.0
    Qult = math.pi * dh_in * Lb_in * tau  # ultimate bond capacity (lb)
    # Design anchor load per the supplement (56.2 kips = 56208 lb)
    Tdesign = 56208.0
    fs_anchor = Qult / Tdesign

    # ---- Flexure Check ----
    Mmax = 62.4  # kip‑ft/ft (maximum demand)
    Mallow = 121.0  # kip‑ft/ft (allowable capacity)
    fs_flexure = Mallow / Mmax

    # ---- Wall Deflection Check ----
    delta_pred = 1.3  # in (predicted max deflection)
    delta_allow = (H_ft * 12.0) / 200.0  # H/200 limit (in)

    # ---- Reporting ----
    def report(name, value, limit, unit=""):
        status = "PASS" if value >= limit else "FAIL"
        margin = value - limit
        print(f"{name}: {value:.3f}{unit} >= {limit}{unit} -> {status} (margin {margin:.3f}{unit})")

    print("=== Item 048 Verification Checks ===")
    report("Base Heave FS", fs_base_heave, min_fs)
    report("Toe Embedment FS", fs_toe, min_fs)
    report("Anchor FS", fs_anchor, min_fs)
    report("Flexure FS", fs_flexure, min_fs)
    # Deflection is a "less‑than" check, so invert logic
    status_defl = "PASS" if delta_pred <= delta_allow else "FAIL"
    margin_defl = delta_allow - delta_pred
    print(f"Wall Deflection: {delta_pred:.3f} in <= {delta_allow:.3f} in -> {status_defl} (margin {margin_defl:.3f} in)")

if __name__ == "__main__":
    main()
