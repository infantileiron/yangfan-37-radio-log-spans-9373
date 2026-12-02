from datetime import datetime

from sqlalchemy import Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, new_id, utcnow


class Supplement(Base):
    __tablename__ = "supplements"
    __table_args__ = (UniqueConstraint("run_id", "sample_id", "field", name="one_supplement_per_item"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    sample_id: Mapped[str] = mapped_column(String(120))
    field: Mapped[str] = mapped_column(String(20))
    value: Mapped[float] = mapped_column(Float)
    actor: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
