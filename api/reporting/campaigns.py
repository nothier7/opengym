"""Staff-only campaign amounts. The public ads route omits fees."""
from fastapi import APIRouter, Depends

from .db import get_conn
from .deps import get_current_staff

router = APIRouter()


@router.get("/api/staff/advertising", dependencies=[Depends(get_current_staff)])
def advertising(conn=Depends(get_conn)):
    return conn.execute(
        """
        SELECT p.name AS partner_name, a.monthly_fee
          FROM ads a JOIN partners p USING (partner_id)
         WHERE a.status = 'active' AND current_date BETWEEN a.start_date AND a.end_date
         ORDER BY a.ad_id
        """
    ).fetchall()
