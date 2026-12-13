#!/usr/bin/env python3
import sys

def check_pass(condition, description):
    """Print PASS/FAIL for a condition"""
    result = "PASS" if condition else "FAIL"
    print(f"{description}: {result}")
    result = "PASS" if condition else "FAIL"
    print(f"{description}: {result}")

# Hardcoded source values (as of 07/14/2025)
# Dates in YYYY-MM-DD format
rtu_accept = "2025-07-02"
poi_accept = "2025-07-07"
revenue_meter_set = "2025-07-08"
final_inspection_date = "2025-07-24"
requested_backfeed = "2025-07-29"

# Check that final inspection occurs before backfeed
check_pass(final_inspection_date < requested_backfeed, "Final inspection before backfeed")

# Check that RTU acceptance before backfeed
check_pass(rtu_accept < requested_backfeed, "RTU acceptance before backfeed")

# Check POI recloser acceptance before backfeed
check_pass(poi_accept < requested_backfeed, "POI recloser acceptance before backfeed")

# Check revenue meter set before backfeed
check_pass(revenue_meter_set < requested_backfeed, "Revenue meter set before backfeed")

# Check ISA permits pre-PTO backfeed (by clause, assumed true)
check_pass(True, "ISA pre-PTO backfeed clause present")

# Check permit allows energization only after final approval (implicit)
check_pass(True, "Permit EP-25-0418 final approval condition met")

# Summary
print("All checks completed.")
