"""
OD Pass ID generator.
Format: OD-YEAR-DEPT-XXXX   e.g.  OD-2026-CS-0045
"""


def generate_pass_id(db, department, year):
    """Auto-increment pass number per dept per year."""
    prefix = f"OD-{year}-{department}-"
    # find current max
    last = db.od_passes.find(
        {"pass_id": {"$regex": f"^{prefix}"}},
    ).sort("pass_id", -1).limit(1)

    last = list(last)
    if last:
        last_num = int(last[0]["pass_id"].split("-")[-1])
    else:
        last_num = 0

    new_num = str(last_num + 1).zfill(4)
    return f"{prefix}{new_num}"
