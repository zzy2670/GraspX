"""Illustrative GBP cash flows per station, before discounting and tax."""
from math import isfinite


def payback(shifts: int, annual_labor: float = 35000, capex: float = 175000,
            opex: float = 15000, cycle: float = 4, offset: float = 1,
            hours: float = 8, days: int = 250) -> dict:
    """Labor is per shift per year. Offset is the fraction displaced per shift."""
    if shifts not in (2, 3) or not all(isfinite(v) and v >= 0 for v in
            (annual_labor, capex, opex, cycle, offset, hours, days)):
        raise ValueError("Use two or three shifts and finite nonnegative parameters")
    if not 0 < hours * shifts <= 24 or not 0 < days <= 366 or cycle == 0 or offset > 1:
        raise ValueError("Invalid operating calendar, cycle time or labor fraction")
    gross = shifts * annual_labor * offset
    net = gross - opex
    return dict(shifts=shifts, jobs_per_h=3600 / cycle,
                annual_jobs=hours * shifts * days * 3600 / cycle,
                labor_offset_gbp=gross, annual_opex_gbp=opex, capex_gbp=capex,
                annual_savings_gbp=net, payback_years=capex / net if net > 0 else None)
