from fastapi import APIRouter, HTTPException, Query

from ..services.shiprocket import get_shipment_details

router = APIRouter(
    prefix="/shipping",
    tags=["Shipping"]
)

@router.get("/couriers")
async def get_couriers(pickup_pincode,delivery_pincode,cod:int=Query(0,ge=0,le=1),weight:float=Query(gt=0)):
    try:
        couriers=await get_shipment_details(
            pickup_pincode=pickup_pincode,
            delivery_pincode=delivery_pincode,
            cod=cod,
            weight=weight
        )

        return {"couriers":couriers}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=502,
            detail=str(e)
        )