from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)
from sqlalchemy import Integer
from db.models.base import Base


class NPC(Base):
    __tablename__ = "NPCs"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
