FEATURES = ("raw", "clear", "overlap", "spill", "reels")


def prepare(rows):
    grouped = [[row for row in rows if row["split"] == group] for group in ("训练","校准","留出","待处理")]
    if min(len(group) for group in grouped[:3]) < 15 or not grouped[3]:
        raise ValueError("需要各至少 15 个训练、校准和留出节目，以及待处理节目。")
    for row in rows:
        clear, overlap, pending = row["clear"], row["overlap"], row["split"] == "待处理"
        if not float(row["reels"]).is_integer():
            raise ValueError("录音盘数须为整数。")
        if clear is not None and clear > row["raw"]:
            raise ValueError("须满足可辨分钟 ≤ 原始分钟。")
        if overlap is not None and (overlap > row["raw"] or (clear is not None and overlap > clear)):
            raise ValueError("须满足重复分钟 ≤ 可辨分钟 ≤ 原始分钟。")
        if pending:
            if row["usable"] is not None:
                raise ValueError("待处理节目应留空实测归档分钟。")
        else:
            if clear is None or overlap is None or row["spill"] is None:
                raise ValueError("训练、校准和留出节目须填写可辨分钟、重复分钟和旁台混入比例。")
            if row["usable"] is None or row["usable"] > clear:
                raise ValueError("历史可归档分钟必填且不可超过可辨分钟。")
    return grouped


def matrix(rows):
    return [[row[key] for key in FEATURES] for row in rows]
