from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..ml.features import get_features
from ..ml.predictor import predict_return

router = APIRouter(
    prefix="/prediction",
    tags=["Prediction"],
)


class ReturnPredictionRequest(BaseModel):
    order_id: int
    user_id: Optional[int] = None
    product_id: Optional[int] = None
    sale_price: Optional[float] = Field(default=None, ge=0)


def _risk_label(probability: float) -> str:
    if probability >= 0.70:
        return "HIGH"
    if probability >= 0.40:
        return "MEDIUM"
    return "LOW"


@router.post("/return-risk")
def predict_order_return(request: ReturnPredictionRequest, db: Session = Depends(get_db)):
    try:
        if request.user_id is not None and request.product_id is not None:
            sale_price = request.sale_price
            if sale_price is None:
                row = db.execute(
                    text("""
                        SELECT sale_price
                        FROM order_items
                        WHERE order_id = :order_id AND user_id = :user_id AND product_id = :product_id
                        LIMIT 1
                    """),
                    {
                        "order_id": request.order_id,
                        "user_id": request.user_id,
                        "product_id": request.product_id,
                    },
                ).mappings().first()
                if row is None:
                    raise ValueError("Order item not found")
                sale_price = float(row["sale_price"] or 0)

            features = get_features(
                user_id=request.user_id,
                product_id=request.product_id,
                order_id=request.order_id,
                sale_price=sale_price,
                db=db,
            )
            result = predict_return(features)
            probability = result["return_prob"]
            risk = _risk_label(probability)
            return {
                "order_id": request.order_id,
                "product_id": request.product_id,
                "prediction": result["prediction"],
                "probability": probability,
                "returnProbability": probability,
                "risk": risk,
            }

        items = db.execute(
            text("""
                SELECT id, user_id, product_id, sale_price
                FROM order_items
                WHERE order_id = :order_id
            """),
            {"order_id": request.order_id},
        ).mappings().all()

        if not items:
            raise ValueError(f"No items found for order {request.order_id}")

        best_prob = -1.0
        best_pred = 0
        best_product_id = items[0]["product_id"]

        for item in items:
            features = get_features(
                user_id=item["user_id"],
                product_id=item["product_id"],
                order_id=request.order_id,
                sale_price=float(item["sale_price"] or 0),
                db=db,
            )
            res = predict_return(features)
            if res["return_prob"] > best_prob:
                best_prob = res["return_prob"]
                best_pred = res["prediction"]
                best_product_id = item["product_id"]

            risk = _risk_label(res["return_prob"])
            db.execute(
                text("""
                    INSERT INTO order_item_predictions (order_item_id, return_probability, risk)
                    VALUES (:item_id, :prob, :risk)
                    ON CONFLICT (order_item_id) DO UPDATE
                    SET return_probability = EXCLUDED.return_probability,
                        risk = EXCLUDED.risk
                """),
                {"item_id": item["id"], "prob": res["return_prob"], "risk": risk},
            )
        db.commit()

        risk = _risk_label(best_prob)
        return {
            "order_id": request.order_id,
            "product_id": best_product_id,
            "prediction": best_pred,
            "probability": best_prob,
            "returnProbability": best_prob,
            "risk": risk,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Return prediction failed") from e
