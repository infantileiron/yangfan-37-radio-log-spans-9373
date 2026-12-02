from .forecast import fit
from .handoff import compile_rows


def analyze(rows, parameter):
    pending, model, scores = fit(rows)
    output = compile_rows(pending,model,parameter)
    notes = ["缓冲在独立校准记录上计算。","缺额用于分配重听和剪校时间。"]
    if any(row["missing_fields"] for row in output):
        notes.append("缺项节目按物理约束取保守分钟的最紧上下界，补录后范围只收窄。")
    return {"rows":output,"summary":f"已生成 {len(output)} 档广播剪藏判断。",
            "metrics":[dict(label=k,value=round(v,5)) for k,v in scores.items()],
            "notes":notes,"model":model}
