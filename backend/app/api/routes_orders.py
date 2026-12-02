from datetime import datetime
from typing import List, Union

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..ml.features import get_features
from ..ml.predictor import predict_return

router = APIRouter(
    prefix="/orders",
    tags=["Orders"],
)


def _risk_label(probability: float) -> str:
    if probability >= 0.70:
        return "HIGH"
    if probability >= 0.40:
        return "MEDIUM"
    return "LOW"


class OrderItemInput(BaseModel):
    productId: Union[int, str]
    quantity: int = Field(gt=0)


class CreateOrderInput(BaseModel):
    customerId: Union[int, str]
    total: float = Field(ge=0)
    items: List[OrderItemInput] = Field(min_length=1)


@router.get("/")
def get_orders(db: Session = Depends(get_db)):
    query = text("""
    WITH recent_orders AS (
        SELECT
            o.order_id,
            o.user_id,
            o.status,
            o.created_at
        FROM orders o
        ORDER BY o.created_at DESC
        LIMIT 100
    ),
    order_item_stats AS (
        SELECT
            oi.order_id,
            oi.product_id,
            p.name AS product_name,
            COUNT(*) AS quantity,
            ROUND(AVG(oi.sale_price)::numeric, 2) AS price,
            SUM(oi.sale_price) AS line_total
        FROM order_items oi
        JOIN products p ON p.id = oi.product_id
        WHERE oi.order_id IN (SELECT order_id FROM recent_orders)
        GROUP BY oi.order_id, oi.product_id, p.name
    ),
    order_items_agg AS (
        SELECT
            order_id,
            JSON_AGG(
                JSON_BUILD_OBJECT(
                    'name', product_name,
                    'quantity', quantity,
                    'price', price
                )
                ORDER BY product_name
            ) AS items,
            COALESCE(SUM(line_total), 0) AS revenue
        FROM order_item_stats
        GROUP BY order_id
    ),
    customer_stats AS (
        SELECT
            oi.user_id,
            COUNT(DISTINCT oi.order_id) AS customer_orders,
            COALESCE(
                COUNT(*) FILTER (WHERE oi.status = 'Returned')::numeric
                / NULLIF(COUNT(oi.id), 0),
                0
            ) AS customer_return_rate
        FROM order_items oi
        WHERE oi.user_id IN (SELECT DISTINCT user_id FROM recent_orders)
        GROUP BY oi.user_id
    ),
    product_stats AS (
        SELECT
            oi.product_id,
            COALESCE(
                COUNT(*) FILTER (WHERE oi.status = 'Returned')::numeric
                / NULLIF(COUNT(oi.id), 0),
                0
            ) AS product_return_rate
        FROM order_items oi
        WHERE oi.product_id IN (SELECT DISTINCT product_id FROM order_item_stats)
        GROUP BY oi.product_id
    ),
    order_risk_agg AS (
        SELECT
            oi.order_id,
            MAX(oip.return_probability) AS cached_prob,
            MAX(COALESCE(ps.product_return_rate, 0)) AS max_product_return_rate
        FROM order_items oi
        LEFT JOIN order_item_predictions oip ON oip.order_item_id = oi.id
        LEFT JOIN product_stats ps ON ps.product_id = oi.product_id
        WHERE oi.order_id IN (SELECT order_id FROM recent_orders)
        GROUP BY oi.order_id
    )
    SELECT
        ro.order_id::text AS id,
        TRIM(COALESCE(u.first_name, '') || ' ' || COALESCE(u.last_name, '')) AS customer,
        COALESCE(u.email, '') AS email,
        ro.created_at AS date,
        COALESCE(ia.items, '[]'::json) AS items,
        ROUND(COALESCE(ia.revenue, 0)::numeric, 2) AS revenue,
        CASE
            WHEN ro.status = 'Complete' THEN 'Delivered'
            ELSE ro.status
        END AS status,
        ora.cached_prob AS "returnProbability",
        ROUND(COALESCE(cs.customer_return_rate, 0)::numeric, 4) AS "customerReturnRate",
        COALESCE(cs.customer_orders, 0) AS "customerOrders",
        CASE
            WHEN ora.cached_prob IS NOT NULL THEN
                CASE
                    WHEN ora.cached_prob >= 0.70 THEN 'HIGH'
                    WHEN ora.cached_prob >= 0.40 THEN 'MEDIUM'
                    ELSE 'LOW'
                END
            WHEN ro.status = 'Returned'
                 OR GREATEST(COALESCE(cs.customer_return_rate, 0), COALESCE(ora.max_product_return_rate, 0)) >= 0.30 THEN 'HIGH'
            WHEN GREATEST(COALESCE(cs.customer_return_rate, 0), COALESCE(ora.max_product_return_rate, 0)) >= 0.15 THEN 'MEDIUM'
            ELSE 'LOW'
        END AS risk
    FROM recent_orders ro
    JOIN users u ON u.user_id = ro.user_id
    LEFT JOIN order_items_agg ia ON ia.order_id = ro.order_id
    LEFT JOIN customer_stats cs ON cs.user_id = ro.user_id
    LEFT JOIN order_risk_agg ora ON ora.order_id = ro.order_id
    ORDER BY ro.created_at DESC;
    """)
    result = db.execute(query).mappings().all()
    return [
        {
            "id": str(row["id"]),
            "customer": row["customer"] or "Unknown",
            "email": row["email"],
            "date": row["date"].isoformat() if hasattr(row["date"], "isoformat") else str(row["date"]),
            "items": row["items"],
            "revenue": float(row["revenue"] or 0),
            "status": row["status"],
            "risk": row["risk"],
            "returnProbability": float(row["returnProbability"]) if row["returnProbability"] is not None else None,
            "customerReturnRate": float(row["customerReturnRate"] or 0),
            "customerOrders": int(row["customerOrders"] or 0),
        }
        for row in result
    ]


@router.post("/")
def create_order(payload: CreateOrderInput, db: Session = Depends(get_db)):
    try:
        raw_uid = str(payload.customerId)
        numeric_uid = int("".join(ch for ch in raw_uid if ch.isdigit()) or "1")
        user_row = db.execute(
            text("SELECT user_id, gender FROM users WHERE user_id = :uid"),
            {"uid": numeric_uid},
        ).mappings().first()
        if user_row is None:
            user_row = db.execute(
                text("SELECT user_id, gender FROM users ORDER BY user_id LIMIT 1")
            ).mappings().first()
        if user_row is None:
            raise HTTPException(status_code=400, detail="No users available in database")

        resolved_products = []
        total_items = 0
        computed_total = 0.0
        for item in payload.items:
            raw_pid = str(item.productId)
            pid = int("".join(ch for ch in raw_pid if ch.isdigit()) or "0")
            prod = db.execute(
                text("SELECT id, retail_price FROM products WHERE id = :pid"),
                {"pid": pid},
            ).mappings().first()
            if prod is None:
                raise HTTPException(status_code=404, detail=f"Product {item.productId} not found")
            price = float(prod["retail_price"] or 0)
            resolved_products.append((prod["id"], item.quantity, price))
            total_items += item.quantity
            computed_total += price * item.quantity

        now = datetime.utcnow()
        db.execute(text("SELECT setval(pg_get_serial_sequence('orders', 'order_id'), COALESCE((SELECT MAX(order_id) FROM orders), 1))"))
        db.execute(text("SELECT setval(pg_get_serial_sequence('order_items', 'id'), COALESCE((SELECT MAX(id) FROM order_items), 1))"))
        order_id = db.execute(
            text("""
                INSERT INTO orders (user_id, status, gender, created_at, num_of_item)
                VALUES (:user_id, 'Processing', :gender, :created_at, :num_of_item)
                RETURNING order_id
            """),
            {
                "user_id": user_row["user_id"],
                "gender": user_row["gender"],
                "created_at": now,
                "num_of_item": total_items,
            },
        ).scalar_one()

        inserted_items = []
        for pid, qty, price in resolved_products:
            for _ in range(qty):
                item_id = db.execute(
                    text("""
                        INSERT INTO order_items (order_id, user_id, product_id, inventory_item_id, status, created_at, sale_price)
                        VALUES (:order_id, :user_id, :product_id, 0, 'Processing', :created_at, :sale_price)
                        RETURNING id
                    """),
                    {
                        "order_id": order_id,
                        "user_id": user_row["user_id"],
                        "product_id": pid,
                        "created_at": now,
                        "sale_price": price,
                    },
                ).scalar_one()
                inserted_items.append((item_id, pid, price))

        db.flush()

        max_prob = 0.0
        for item_id, pid, price in inserted_items:
            try:
                feats = get_features(
                    user_id=user_row["user_id"],
                    product_id=pid,
                    order_id=order_id,
                    sale_price=price,
                    db=db,
                )
                pred = predict_return(feats)
                prob = float(pred["return_prob"])
                risk = _risk_label(prob)
                if prob > max_prob:
                    max_prob = prob
                db.execute(
                    text("""
                        INSERT INTO order_item_predictions (order_item_id, return_probability, risk)
                        VALUES (:item_id, :prob, :risk)
                        ON CONFLICT (order_item_id) DO UPDATE
                        SET return_probability = EXCLUDED.return_probability,
                            risk = EXCLUDED.risk
                    """),
                    {"item_id": item_id, "prob": prob, "risk": risk},
                )
            except Exception:
                pass

        db.commit()
        return {
            "id": str(order_id),
            "total": round(payload.total or computed_total, 2),
            "status": "Processing",
            "estimatedDelivery": "3–5 days",
            "returnProbability": round(max_prob, 4),
            "risk": _risk_label(max_prob),
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Order creation failed: {e}") from e


@router.get("/user/{user_id}")
def get_user_orders(user_id: int, db: Session = Depends(get_db)):
    query = text("""
        WITH user_orders AS (
            SELECT
                o.order_id,
                o.status,
                o.created_at
            FROM orders o
            WHERE o.user_id = :user_id
            ORDER BY o.created_at DESC
            LIMIT 50
        ),
        item_agg AS (
            SELECT
                oi.order_id,
                JSON_AGG(
                    JSON_BUILD_OBJECT(
                        'name', p.name,
                        'quantity', cnt,
                        'price', unit_price
                    )
                    ORDER BY p.name
                ) AS items,
                SUM(line_total) AS total
            FROM (
                SELECT
                    oi.order_id,
                    oi.product_id,
                    COUNT(*) AS cnt,
                    ROUND(AVG(oi.sale_price)::numeric, 2) AS unit_price,
                    SUM(oi.sale_price) AS line_total
                FROM order_items oi
                WHERE oi.order_id IN (SELECT order_id FROM user_orders)
                GROUP BY oi.order_id, oi.product_id
            ) oi
            JOIN products p ON p.id = oi.product_id
            GROUP BY oi.order_id
        ),
        pred_agg AS (
            SELECT
                oi.order_id,
                MAX(oip.return_probability) AS return_probability
            FROM order_items oi
            LEFT JOIN order_item_predictions oip ON oip.order_item_id = oi.id
            WHERE oi.order_id IN (SELECT order_id FROM user_orders)
            GROUP BY oi.order_id
        )
        SELECT
            uo.order_id::text AS id,
            uo.created_at AS date,
            CASE WHEN uo.status = 'Complete' THEN 'Delivered' ELSE uo.status END AS status,
            COALESCE(ia.items, '[]'::json) AS items,
            ROUND(COALESCE(ia.total, 0)::numeric, 2) AS total,
            pa.return_probability AS "returnProbability",
            CASE
                WHEN pa.return_probability IS NOT NULL THEN
                    CASE
                        WHEN pa.return_probability >= 0.70 THEN 'HIGH'
                        WHEN pa.return_probability >= 0.40 THEN 'MEDIUM'
                        ELSE 'LOW'
                    END
                ELSE NULL
            END AS risk
        FROM user_orders uo
        LEFT JOIN item_agg ia ON ia.order_id = uo.order_id
        LEFT JOIN pred_agg pa ON pa.order_id = uo.order_id
        ORDER BY uo.created_at DESC;
    """)
    rows = db.execute(query, {"user_id": user_id}).mappings().all()
    return [
        {
            "id": str(r["id"]),
            "date": r["date"].isoformat() if hasattr(r["date"], "isoformat") else str(r["date"]),
            "status": r["status"],
            "items": r["items"],
            "total": float(r["total"] or 0),
            "returnProbability": float(r["returnProbability"]) if r["returnProbability"] is not None else None,
            "risk": r["risk"],
        }
        for r in rows
    ]
