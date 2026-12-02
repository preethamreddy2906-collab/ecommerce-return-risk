import logging
import os
import time
import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

SHIPROCKET_URL = "https://apiv2.shiprocket.in/v1/external/auth/login"
_TOKEN_CACHE: dict[str, object] = {"token": None, "expires_at": 0.0}


async def get_shiprocket_token():
    now = time.time()
    cached = _TOKEN_CACHE.get("token")
    expires_at = float(_TOKEN_CACHE.get("expires_at") or 0.0)
    if cached and now < expires_at:
        return str(cached)

    email = os.getenv("SHIPROCKET_EMAIL")
    password = os.getenv("SHIPROCKET_PASSWORD")
    if not email or not password:
        raise RuntimeError("Shiprocket credentials are missing")

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(SHIPROCKET_URL, json={"email": email, "password": password})
        response.raise_for_status()
        data = response.json()
        token = data["token"]
        _TOKEN_CACHE["token"] = token
        _TOKEN_CACHE["expires_at"] = now + 3600.0
        return token


async def get_shipment_details(pickup_pincode, delivery_pincode, cod, weight):
    url = "https://apiv2.shiprocket.in/v1/external/courier/serviceability/"
    token = await get_shiprocket_token()

    params = {
        "pickup_postcode": pickup_pincode,
        "delivery_postcode": delivery_pincode,
        "cod": cod,
        "weight": weight,
    }

    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(url, params=params, headers=headers)
        if response.is_error:
            logger.error("Courier API error (%s): %s", response.status_code, response.text)
        response.raise_for_status()
        payload = response.json()

        couriers = payload.get("data", {}).get("available_courier_companies", [])
        recommended_id = payload.get("data", {}).get("recommended_courier_company_id")

        if not couriers:
            logger.warning(
                "No available courier companies found for pickup_pincode=%s, delivery_pincode=%s",
                pickup_pincode,
                delivery_pincode,
            )
            return []

        results = []
        for c in couriers:
            results.append({
                "courier_id": c["courier_company_id"],
                "courier_name": c["courier_name"],
                "cost": c["rate"],
                "freight_charge": c["freight_charge"],
                "delivery_days": c["estimated_delivery_days"],
                "estimated_delivery": c["etd"],
                "charge_weight": c["charge_weight"],
                "cod_available": c["cod"] == 1,
                "cod_charges": c["cod_charges"],
                "rto_charge": c["rto_charges"],
                "courier_rating": c["rating"],
                "delivery_performance": c["delivery_performance"],
                "pickup_performance": c["pickup_performance"],
                "tracking_performance": c["tracking_performance"],
                "rto_performance": c["rto_performance"],
                "realtime_tracking": c["realtime_tracking"],
                "is_surface": c["is_surface"],
                "is_international": c["is_international"],
                "zone": c["zone"],
                "is_shiprocket_recommended": c["courier_company_id"] == recommended_id,
            })

        results.sort(key=lambda x: (not x["is_shiprocket_recommended"], float(x["cost"] or 0)))
        return results


async def track_shipment(order_id: int | str | None = None, awb_code: str | None = None):
    """Fetch live tracking details from Shiprocket by AWB code or Shiprocket order_id."""
    token = await get_shiprocket_token()
    headers = {"Authorization": f"Bearer {token}"}

    if awb_code:
        url = f"https://apiv2.shiprocket.in/v1/external/courier/track/awb/{awb_code}"
        params = None
    elif order_id is not None:
        url = "https://apiv2.shiprocket.in/v1/external/courier/track"
        params = {"order_id": str(order_id)}
    else:
        raise ValueError("Either awb_code or order_id must be provided")

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(url, params=params, headers=headers)
        if response.is_error:
            logger.warning("Shiprocket track API (%s): %s", response.status_code, response.text)
            return None
        payload = response.json()

    tracking_data = payload.get("tracking_data") if isinstance(payload, dict) else None
    if not tracking_data and isinstance(payload, list) and payload:
        tracking_data = payload[0].get("tracking_data")
    if not tracking_data or tracking_data.get("track_status") == 0:
        return None

    shipment_track = (tracking_data.get("shipment_track") or [{}])[0]
    activities = tracking_data.get("shipment_track_activities") or []

    return {
        "source": "shiprocket",
        "awb_code": shipment_track.get("awb_code") or awb_code,
        "courier_name": shipment_track.get("courier_name"),
        "current_status": shipment_track.get("current_status") or "In Transit",
        "origin": shipment_track.get("origin"),
        "destination": shipment_track.get("destination"),
        "etd": tracking_data.get("etd") or shipment_track.get("edd"),
        "track_url": tracking_data.get("track_url"),
        "activities": [
            {
                "date": a.get("date"),
                "status": a.get("status") or a.get("sr-status-label"),
                "activity": a.get("activity"),
                "location": a.get("location"),
            }
            for a in activities
        ],
    }

