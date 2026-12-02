import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..services.shiprocket import get_shipment_details, track_shipment

router = APIRouter(
    prefix="/shipping",
    tags=["Shipping"],
)

DEFAULT_PICKUP_PINCODE = "110001"
DELIVERY_PINCODE_POOL = ["560001", "400001", "600001", "411001", "110002"]


def _resolve_indian_pincode(postal_code: Optional[str], order_id: int) -> str:
    if postal_code and re.fullmatch(r"\d{6}", postal_code.strip()):
        return postal_code.strip()
    return DELIVERY_PINCODE_POOL[order_id % len(DELIVERY_PINCODE_POOL)]


@router.get("/couriers")
async def get_couriers(
    pickup_pincode: str,
    delivery_pincode: str,
    cod: int = Query(0, ge=0, le=1),
    weight: float = Query(0.5, gt=0),
):
    try:
        couriers = await get_shipment_details(
            pickup_pincode=pickup_pincode,
            delivery_pincode=delivery_pincode,
            cod=cod,
            weight=weight,
        )
        return {"couriers": couriers}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/track/{order_id}")
async def track_order_shipment(
    order_id: int,
    awb: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    row = db.execute(
        text("""
            SELECT
                o.order_id,
                o.status,
                o.created_at,
                o.shipped_at,
                o.delivered_at,
                o.returned_at,
                u.city,
                u.country
            FROM orders o
            JOIN users u ON u.user_id = o.user_id
            WHERE o.order_id = :order_id
        """),
        {"order_id": order_id},
    ).mappings().first()

    if row is None:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found")

    try:
        live = await track_shipment(order_id=order_id, awb_code=awb)
    except Exception:
        live = None

    if live is not None:
        return {"order_id": order_id, **live}

    status = "Delivered" if row["status"] == "Complete" else row["status"]
    dest = ", ".join(p for p in [row["city"], row["country"]] if p) or "Customer destination"
    activities = []
    if row["created_at"]:
        activities.append({
            "date": row["created_at"].isoformat(),
            "status": "Order Placed",
            "activity": "Order confirmed and queued for fulfillment",
            "location": "Fulfillment Center",
        })
    if row["shipped_at"] or status in ("Shipped", "Delivered", "Returned"):
        activities.append({
            "date": (row["shipped_at"] or row["created_at"]).isoformat() if (row["shipped_at"] or row["created_at"]) else None,
            "status": "Shipped",
            "activity": "Handed over to courier partner",
            "location": "Origin Hub",
        })
    if row["delivered_at"] or status in ("Delivered", "Returned"):
        activities.append({
            "date": (row["delivered_at"] or row["shipped_at"] or row["created_at"]).isoformat() if (row["delivered_at"] or row["shipped_at"] or row["created_at"]) else None,
            "status": "Delivered",
            "activity": "Package delivered to customer",
            "location": dest,
        })
    if row["returned_at"] or status == "Returned":
        activities.append({
            "date": (row["returned_at"] or row["delivered_at"] or row["created_at"]).isoformat() if (row["returned_at"] or row["delivered_at"] or row["created_at"]) else None,
            "status": "Returned",
            "activity": "Return initiated and picked up",
            "location": dest,
        })
    if status == "Cancelled":
        activities.append({
            "date": row["created_at"].isoformat() if row["created_at"] else None,
            "status": "Cancelled",
            "activity": "Order cancelled prior to dispatch",
            "location": "Fulfillment Center",
        })

    activities.reverse()
    return {
        "order_id": order_id,
        "source": "order_fulfillment",
        "awb_code": awb,
        "courier_name": None,
        "current_status": status,
        "origin": f"Warehouse ({DEFAULT_PICKUP_PINCODE})",
        "destination": dest,
        "etd": None,
        "track_url": None,
        "activities": activities,
    }


@router.get("/order/{order_id}")
async def get_order_shipping_options(
    order_id: int,
    pickup_pincode: Optional[str] = Query(None),
    delivery_pincode: Optional[str] = Query(None),
    cod: int = Query(0, ge=0, le=1),
    weight: Optional[float] = Query(None, gt=0),
    db: Session = Depends(get_db),
):
    row = db.execute(
        text("""
            SELECT
                o.order_id,
                COALESCE(o.num_of_item, 1) AS num_of_item,
                u.postal_code,
                u.city,
                u.country
            FROM orders o
            JOIN users u ON u.user_id = o.user_id
            WHERE o.order_id = :order_id
        """),
        {"order_id": order_id},
    ).mappings().first()

    if row is None:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found")

    resolved_pickup = pickup_pincode or DEFAULT_PICKUP_PINCODE
    resolved_delivery = delivery_pincode or _resolve_indian_pincode(row["postal_code"], order_id)
    resolved_weight = round(weight if weight is not None else max(0.5, int(row["num_of_item"] or 1) * 0.5), 2)

    try:
        couriers = await get_shipment_details(
            pickup_pincode=resolved_pickup,
            delivery_pincode=resolved_delivery,
            cod=cod,
            weight=resolved_weight,
        )
        return {
            "order_id": order_id,
            "pickup_pincode": resolved_pickup,
            "delivery_pincode": resolved_delivery,
            "weight": resolved_weight,
            "cod": cod,
            "couriers": couriers,
        }
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/track/{order_id}")
async def track_order_shipment(
    order_id: int,
    awb: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    row = db.execute(
        text("""
            SELECT
                o.order_id,
                o.status,
                o.created_at,
                o.shipped_at,
                o.delivered_at,
                o.returned_at,
                u.city,
                u.country
            FROM orders o
            JOIN users u ON u.user_id = o.user_id
            WHERE o.order_id = :order_id
        """),
        {"order_id": order_id},
    ).mappings().first()

    if row is None:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found")

    try:
        live = await track_shipment(order_id=order_id, awb_code=awb)
    except Exception:
        live = None

    if live is not None:
        return {"order_id": order_id, **live}

    status = "Delivered" if row["status"] == "Complete" else row["status"]
    dest = ", ".join(p for p in [row["city"], row["country"]] if p) or "Customer destination"
    activities = []
    if row["created_at"]:
        activities.append({
            "date": row["created_at"].isoformat(),
            "status": "Order Placed",
            "activity": "Order confirmed and queued for fulfillment",
            "location": "Fulfillment Center",
        })
    if row["shipped_at"] or status in ("Shipped", "Delivered", "Returned"):
        activities.append({
            "date": (row["shipped_at"] or row["created_at"]).isoformat() if (row["shipped_at"] or row["created_at"]) else None,
            "status": "Shipped",
            "activity": "Handed over to courier partner",
            "location": "Origin Hub",
        })
    if row["delivered_at"] or status in ("Delivered", "Returned"):
        activities.append({
            "date": (row["delivered_at"] or row["shipped_at"] or row["created_at"]).isoformat() if (row["delivered_at"] or row["shipped_at"] or row["created_at"]) else None,
            "status": "Delivered",
            "activity": "Package delivered to customer",
            "location": dest,
        })
    if row["returned_at"] or status == "Returned":
        activities.append({
            "date": (row["returned_at"] or row["delivered_at"] or row["created_at"]).isoformat() if (row["returned_at"] or row["delivered_at"] or row["created_at"]) else None,
            "status": "Returned",
            "activity": "Return initiated and picked up",
            "location": dest,
        })
    if status == "Cancelled":
        activities.append({
            "date": row["created_at"].isoformat() if row["created_at"] else None,
            "status": "Cancelled",
            "activity": "Order cancelled prior to dispatch",
            "location": "Fulfillment Center",
        })

    activities.reverse()
    return {
        "order_id": order_id,
        "source": "order_fulfillment",
        "awb_code": awb,
        "courier_name": None,
        "current_status": status,
        "origin": f"Warehouse ({DEFAULT_PICKUP_PINCODE})",
        "destination": dest,
        "etd": None,
        "track_url": None,
        "activities": activities,
    }