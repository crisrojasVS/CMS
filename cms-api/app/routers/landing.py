from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..models import LandingConfig
from ..schemas import Landing, LandingOut
from ..security import require_admin

LANDING_ID = 1

router = APIRouter(prefix="/api/admin/landing", tags=["Admin · Landing"], dependencies=[Depends(require_admin)])


def read_landing(db: Session) -> LandingOut:
    row = db.get(LandingConfig, LANDING_ID)
    if row is None:
        return LandingOut()
    return LandingOut(**row.data, updated_at=row.updated_at)


@router.get("", response_model=LandingOut)
def get_landing(db: Session = Depends(get_db)):
    return read_landing(db)


@router.put("", response_model=LandingOut)
def update_landing(data: Landing, db: Session = Depends(get_db)):
    row = db.get(LandingConfig, LANDING_ID)
    if row is None:
        row = LandingConfig(id=LANDING_ID)
        db.add(row)
    row.data = data.model_dump(mode="json")
    row.updated_at = utcnow()
    db.commit()
    return read_landing(db)
