from collections import defaultdict
from math import ceil

from .bounds import interval


def assess_row(row, model, target):
    span = interval(row, model)
    floor = span["floor_low"]
    missing = ceil(max(0, target-floor)*10)/10
    return dict(sample_id=row["sample_id"],band=row["band"],
                estimated=round((span["low"]+span["high"])/2,2),
                estimated_low=round(span["low"],2),estimated_high=round(span["high"],2),
                floor=floor,floor_high=span["floor_high"],missing=missing,
                missing_fields=span["missing_fields"],decision="补听" if missing else "可成档")


def compile_rows(rows, model, target):
    return sorted((assess_row(row, model, target) for row in rows),key=lambda row:(-row["missing"],row["sample_id"]))


def project_handoff(result, approved):
    groups = defaultdict(lambda: dict(missing_minutes=0,estimated_minutes=0,replay=[],approved_replay=[]))
    for row in result["rows"]:
        group = groups[row["band"]]
        group["estimated_minutes"] = round(group["estimated_minutes"] + row["estimated"],2)
        group["missing_minutes"] = round(group["missing_minutes"] + row["missing"],1)
        if row["missing"]:
            group["replay"].append(row["sample_id"])
            if row["sample_id"] in approved:
                group["approved_replay"].append(row["sample_id"])
    return {"rows":result["rows"], "frequency_bands":dict(groups)}
