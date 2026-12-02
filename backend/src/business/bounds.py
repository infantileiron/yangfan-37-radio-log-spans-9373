"""待处理节目缺项时，保守归档分钟在物理可行域上的最紧上下界。

拟合结果是原始特征的仿射函数。缺项（可辨分钟、重复分钟、旁台混入比例）
在物理约束（0 ≤ 重复 ≤ 可辨 ≤ 原始，0 ≤ 混入 ≤ 1）内任意取值时，
保守分钟 = floor(max(0, min(max(预测, 0), 可辨) - 缓冲) * 10) / 10。
固定可辨 c 后，预测关于其余缺项是仿射的，最值落在可行域顶点；关于 c 的
上下包络是分段线性函数，转折点只出现在 c 的边界、重复上界拐点以及包络
与 0、c 的交点。枚举这些候选点即得最紧上下界，补录缺项只会收窄范围。
"""
from math import floor

FIELDS = ("clear", "overlap", "spill")


def conservative(value, margin):
    return floor(max(0.0, value - margin) * 10) / 10


def _candidates(phi, c_lo, c_hi, kink):
    """分段线性包络在 [c_lo, c_hi] 上的所有可能转折点。"""
    points = {c_lo, c_hi}
    cuts = sorted({c_lo, c_hi, min(max(kink, c_lo), c_hi)})
    for a, b in zip(cuts, cuts[1:]):
        if not a < b:
            continue
        fa, fb = phi(a), phi(b)
        slope = (fb - fa) / (b - a)
        if slope:
            root = a - fa / slope
            if a <= root <= b:
                points.add(root)
        if slope != 1:
            root = (fa - slope * a) / (1 - slope)
            if a <= root <= b:
                points.add(root)
    return points


def interval(known, model):
    """known 含 raw/reels，clear/overlap/spill 可为 None。返回可行域上的最值。"""
    weights = model["weights"]
    raw = known["raw"]
    clear, overlap, spill = (known.get(key) for key in FIELDS)
    s_lo, s_hi = (0.0, 1.0) if spill is None else (spill, spill)
    o_lo = 0.0 if overlap is None else overlap
    o_hi = raw if overlap is None else overlap
    c_lo = max(0.0, o_lo) if clear is None else clear
    c_hi = raw if clear is None else clear
    if c_lo > c_hi or o_lo > min(o_hi, c_hi) or s_lo > s_hi:
        raise ValueError("缺项取值在物理约束下无可行组合。")
    base = model["intercept"] + weights["raw"] * raw + weights["reels"] * known["reels"]
    w_c, w_o, w_s = weights["clear"], weights["overlap"], weights["spill"]
    s_max = w_s * (s_hi if w_s >= 0 else s_lo)
    s_min = w_s * (s_lo if w_s >= 0 else s_hi)

    def phi_max(c):  # 可辨固定为 c 时，其余缺项取遍可行域的预测最大值
        overlap_term = w_o * min(o_hi, c) if w_o >= 0 else w_o * o_lo
        return base + s_max + w_c * c + overlap_term

    def phi_min(c):
        overlap_term = w_o * o_lo if w_o >= 0 else w_o * min(o_hi, c)
        return base + s_min + w_c * c + overlap_term

    points = _candidates(phi_max, c_lo, c_hi, o_hi) | _candidates(phi_min, c_lo, c_hi, o_hi)
    low = min(min(max(phi_min(c), 0.0), c) for c in points)
    high = max(min(max(phi_max(c), 0.0), c) for c in points)
    return {
        "missing_fields": [key for key, value in zip(FIELDS, (clear, overlap, spill)) if value is None],
        "low": low,
        "high": high,
        "floor_low": conservative(low, model["margin"]),
        "floor_high": conservative(high, model["margin"]),
    }
