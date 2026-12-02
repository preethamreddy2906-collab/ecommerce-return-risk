from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..database.connection import get_db
from ..database.models import User

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


@router.get("/")
def get_users(
    db: Session = Depends(get_db)
):
    query=text("""
WITH customer_stats AS
(SELECT u.user_id,u.first_name || ' ' || u.last_name as name,
COUNT(DISTINCT o.order_id) AS orders,
COALESCE(SUM(o.sale_price),0) as revenue,

COALESCE(
        COUNT(*) FILTER(WHERE o.status='Returned')::numeric
        / NULLIF(COUNT(o.id),0),0
)AS return_rate

FROM users u
LEFT JOIN order_items o 
ON o.user_id=u.user_id
AND o.created_at >= DATE '2021-06-13'
GROUP BY u.user_id,u.first_name,u.last_name)



SELECT
    cs.user_id AS id,
    cs.name,
    cs.orders,
    ROUND(cs.revenue::numeric, 2) AS revenue,

    ROUND(cs.return_rate::numeric, 4) AS "returnRate",

    CASE
        WHEN cs.return_rate >= 0.30 THEN 'HIGH'
        WHEN cs.return_rate >= 0.15 THEN 'MEDIUM'
        ELSE 'LOW'
    END AS risk,

    CASE
        WHEN cs.orders > 1 THEN true
        ELSE false
    END AS "returningCustomer"



FROM customer_stats cs
ORDER BY cs.revenue DESC, cs.orders DESC
LIMIT 1000;

""")
    result = db.execute(query)
    users=[
        dict(row._mapping)
        for row in result
    ]
    return users


@router.get("/profiles")
def get_customer_profiles(db: Session = Depends(get_db)):
    """Return a curated set of real DB customer profiles spanning risk levels and countries."""
    query = text("""
        WITH user_stats AS (
            SELECT
                u.user_id AS id,
                TRIM(COALESCE(u.first_name, '') || ' ' || COALESCE(u.last_name, '')) AS name,
                COALESCE(u.email, '') AS email,
                COALESCE(u.country, 'Unknown') AS country,
                COALESCE(u.city, '') AS city,
                COALESCE(u.age, 30) AS age,
                COALESCE(u.gender, 'U') AS gender,
                COUNT(DISTINCT oi.order_id) AS orders,
                COUNT(oi.id) AS items,
                ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue,
                COALESCE(
                    ROUND(
                        (COUNT(*) FILTER (WHERE oi.status = 'Returned')::numeric / NULLIF(COUNT(oi.id), 0)),
                        4
                    ),
                    0
                ) AS return_rate
            FROM users u
            LEFT JOIN order_items oi ON oi.user_id = u.user_id
            WHERE u.country IS NOT NULL
            GROUP BY u.user_id, u.first_name, u.last_name, u.email, u.country, u.city, u.age, u.gender
        ),
        classified AS (
            SELECT
                *,
                CASE
                    WHEN orders = 0 THEN 'NEW'
                    WHEN return_rate >= 0.45 AND orders >= 3 THEN 'HIGH'
                    WHEN return_rate >= 0.15 AND return_rate < 0.30 AND orders >= 3 THEN 'MEDIUM'
                    WHEN return_rate < 0.10 AND orders >= 3 THEN 'LOW'
                    ELSE 'OTHER'
                END AS bucket,
                CASE
                    WHEN return_rate >= 0.30 THEN 'HIGH'
                    WHEN return_rate >= 0.15 THEN 'MEDIUM'
                    ELSE 'LOW'
                END AS risk
            FROM user_stats
        ),
        picked_high AS (
            SELECT DISTINCT ON (country) *
            FROM classified
            WHERE bucket = 'HIGH' AND country IN ('United States', 'Brasil', 'China')
            ORDER BY country, return_rate DESC, orders DESC
        ),
        picked_medium AS (
            SELECT DISTINCT ON (country) *
            FROM classified
            WHERE bucket = 'MEDIUM' AND country IN ('United Kingdom', 'Germany')
            ORDER BY country, orders DESC, revenue DESC
        ),
        picked_low AS (
            SELECT DISTINCT ON (country) *
            FROM classified
            WHERE bucket = 'LOW' AND country IN ('Japan', 'France')
            ORDER BY country, orders DESC, revenue DESC
        ),
        picked_new AS (
            SELECT *
            FROM classified
            WHERE bucket = 'NEW' AND country = 'Australia'
            ORDER BY id
            LIMIT 1
        )
        SELECT
            id::text AS id,
            name,
            email,
            country,
            city,
            age,
            gender,
            orders,
            revenue,
            return_rate AS "returnRate",
            risk,
            CASE
                WHEN bucket = 'NEW' THEN 'New Buyer'
                WHEN risk = 'HIGH' THEN 'High Return Risk'
                WHEN risk = 'MEDIUM' THEN 'Moderate Risk'
                ELSE 'Loyal Low Risk'
            END AS persona
        FROM (
            SELECT * FROM picked_high
            UNION ALL
            SELECT * FROM picked_medium
            UNION ALL
            SELECT * FROM picked_low
            UNION ALL
            SELECT * FROM picked_new
        ) profiles
        ORDER BY
            CASE risk WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END,
            orders DESC;
    """)
    rows = db.execute(query).mappings().all()
    return [
        {
            "id": str(r["id"]),
            "name": r["name"],
            "email": r["email"],
            "country": r["country"],
            "city": r["city"],
            "age": int(r["age"] or 30),
            "gender": r["gender"],
            "orders": int(r["orders"] or 0),
            "revenue": float(r["revenue"] or 0),
            "returnRate": float(r["returnRate"] or 0),
            "risk": r["risk"],
            "persona": r["persona"],
        }
        for r in rows
    ]

@router.get("/{user_id}")
def get_user_history(
    user_id:int,
    db:Session=Depends(get_db)
):
    query=text("""
        WITH 
        customer_history AS(
        SELECT o.user_id,
            json_agg(
                        json_build_object(
                            'orderId',o.order_id::text,
                            'date',o.created_at,
                            'amount',ROUND(o.sale_price::numeric, 2),
                            'returned',o.status='Returned'

                        )    ORDER BY o.created_at DESC   
            ) AS history
            FROM order_items o
            WHERE o.user_id=:user_id AND o.created_at >= DATE '2021-06-13'
            GROUP BY o.user_id

        ),

        favourite_categories AS (
        SELECT user_id,array_agg(product_category ORDER BY category_count DESC) AS categories
        FROM(
        SELECT o.user_id,p.category AS product_category,
        COUNT(*) AS category_count,

        ROW_NUMBER() OVER(
                PARTITION BY o.user_id
                ORDER BY Count(*) DESC
        )AS rn
        FROM order_items o
        JOIN products p
        ON p.id=o.product_id
        WHERE o.user_id=:user_id AND o.created_at >= DATE '2021-06-13'
        GROUP BY
        o.user_id,p.category
            )x
            WHERE rn<=3
            GROUP BY user_id
        )

        SELECT 
        COALESCE(fc.categories, ARRAY[]::text[]) AS "favoriteCategories",

            COALESCE(
                ch.history,
                '[]'::json
            ) AS history

        FROM customer_history ch
        LEFT JOIN favourite_categories fc
            ON fc.user_id = ch.user_id;

        """)

    result=db.execute(query,{"user_id":user_id})
    row=result.fetchone()
    if row is None:
        return {
            "favoriteCategories": [],
            "history": []
        }

    return dict(row._mapping)


    
