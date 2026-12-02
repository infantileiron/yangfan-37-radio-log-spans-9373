from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.business.bounds import FIELDS
from src.business.handoff import assess_row
from src.business.profile import PROFILE
from src.config.settings import Session
from src.constants.workflow import Stage
from src.models.dataset import Dataset
from src.models.run import Run
from src.models.supplement import Supplement
from src.schemas.resources import supplement_view
from src.services.audit import record

LIMITS = {column["key"]: column for column in PROFILE["columns"]}


def _ready(run, action):
    if run.status != Stage.SUCCEEDED.value or run.result is None:
        raise HTTPException(409, f"实算完成后才能{action}。")
    if "model" not in run.result:
        raise HTTPException(409, "此计算单缺少拟合参数，请提交新的计算单。")


def _pending_row(db, run, sample_id):
    dataset = db.get(Dataset, run.dataset_id)
    for row in dataset.rows:
        if row["sample_id"] == sample_id:
            if row["split"] != "待处理":
                raise HTTPException(422, "仅待处理节目允许补录缺项。")
            return row
    raise HTTPException(422, "补录样本不属于这次计算。")


def _supplements(db, run_id, sample_id=None):
    query = select(Supplement).where(Supplement.run_id == run_id)
    if sample_id is not None:
        query = query.where(Supplement.sample_id == sample_id)
    return db.scalars(query.order_by(Supplement.created_at, Supplement.id)).all()


def _known(row, supplements):
    known = {key: row[key] for key in FIELDS}
    for supplement in supplements:
        known[supplement.field] = supplement.value
    return known


def _check_merge(known, raw):
    clear, overlap = known["clear"], known["overlap"]
    if clear is not None and clear > raw:
        raise HTTPException(422, "合并后不合法：须满足可辨分钟 ≤ 原始分钟。")
    if overlap is not None and (overlap > raw or (clear is not None and overlap > clear)):
        raise HTTPException(422, "合并后不合法：须满足重复分钟 ≤ 可辨分钟 ≤ 原始分钟。")


def _row_view(row, known, run):
    view = assess_row({**row, **known}, run.result["model"], run.parameter)
    view["known"] = known
    return view


def add(run_id, body, actor):
    with Session.begin() as db:
        run = db.scalar(select(Run).where(Run.id == run_id).with_for_update())
        if run is None:
            raise HTTPException(404, "计算单不存在。")
        _ready(run, "补录缺项")
        row = _pending_row(db, run, body.sample_id)
        column = LIMITS[body.field]
        if not column["min"] <= body.value <= column["max"]:
            raise HTTPException(422, f"「{column['label']}」超出允许范围。")
        supplements = _supplements(db, run_id, body.sample_id)
        known = _known(row, supplements)
        current = known[body.field]
        if current is not None:
            if current == body.value:
                existing = next((item for item in supplements if item.field == body.field), None)
                return {"created": False, "supplement": supplement_view(existing) if existing else None,
                        "row": _row_view(row, known, run)}
            raise HTTPException(409, "同项已存在不同取值，拒绝后到补录。")
        merged = {**known, body.field: body.value}
        _check_merge(merged, row["raw"])
        supplement = Supplement(run_id=run.id, sample_id=body.sample_id, field=body.field, value=body.value, actor=actor)
        try:
            with db.begin_nested():
                db.add(supplement)
                db.flush()
        except IntegrityError as exc:
            raise HTTPException(409, "同项已存在补录，拒绝后到补录。") from exc
        record(db, actor, "supplement_added", run.id)
        return {"created": True, "supplement": supplement_view(supplement), "row": _row_view(row, merged, run)}


def list_supplements(run_id):
    with Session() as db:
        run = db.get(Run, run_id)
        if run is None:
            raise HTTPException(404, "计算单不存在。")
        _ready(run, "查询补录")
        dataset = db.get(Dataset, run.dataset_id)
        supplements = _supplements(db, run_id)
        by_sample = defaultdict(list)
        for supplement in supplements:
            by_sample[supplement.sample_id].append(supplement)
        rows = []
        for row in dataset.rows:
            if row["split"] != "待处理":
                continue
            known = _known(row, by_sample.get(row["sample_id"], ()))
            if row["sample_id"] in by_sample or any(row[key] is None for key in FIELDS):
                rows.append(_row_view(row, known, run))
        return {"run_id": run_id, "supplements": [supplement_view(item) for item in supplements],
                "rows": sorted(rows, key=lambda item: item["sample_id"])}
