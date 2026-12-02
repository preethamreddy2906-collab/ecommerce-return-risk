import os
import httpx

from dotenv import load_dotenv
load_dotenv()

SHIPROCKET_URL="https://apiv2.shiprocket.in/v1/external/auth/login"

async def get_shiprocket_token():
    email=os.getenv("SHIPROCKET_EMAIL")
    password=os.getenv("SHIPROCKET_PASSWORD")
    if not email or not password:
        raise RuntimeError("Shiprocket credentials are missing")
    async with httpx.AsyncClient(timeout=30.0) as client:
        response=await client.post(SHIPROCKET_URL,json={"email":email,"password":password})
        print(response)
        response.raise_for_status()
        data=response.json()
        return data["token"]

import logging

logger = logging.getLogger(__name__)

async def get_shipment_details(pickup_pincode, delivery_pincode, cod, weight):
    url = "https://apiv2.shiprocket.in/v1/external/courier/serviceability/"
    token = await get_shiprocket_token()

    params = {
        "pickup_postcode": pickup_pincode,
        "delivery_postcode": delivery_pincode,
        "cod": cod,
        "weight": weight
    }

    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(url, params=params, headers=headers)
        print("Courier API status:", response.status_code)
        print("Response:",response.json())

        if response.is_error:
            print("Courier API error:", response.text)
        response.raise_for_status()
        response = response.json()

        couriers = response["data"].get("available_courier_companies", [])
        recommended_id = response["data"].get("recommended_courier_company_id")

        if not couriers:
            logger.warning(
                "No available courier companies found for "
                "pickup_pincode=%s, delivery_pincode=%s",
                pickup_pincode,
                delivery_pincode
            )
            logger.info("Full API response data: %s", response["data"])
            return []

        results = []

        for c in couriers:
            print(c)
            result = {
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
                "is_shiprocket_recommended":
                    c["courier_company_id"] == recommended_id
            }

            results.append(result)
            
        return results

