from fastapi import APIRouter,Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..database.connection import get_db
from ..database.models import Products

router=APIRouter(
    prefix="/products",
    tags=["Products"]
)

@router.get("/")
def get_products(db:Session=Depends(get_db)):
    query=text("""
WITH product_stats AS (
    SELECT
        p.id,
        p.name,
        p.category,
        p.brand,
        ROUND(COALESCE(p.retail_price, 0)::numeric, 2) AS price,
        COALESCE(SUM(oi.sale_price), 0) AS revenue,
        COUNT(oi.id) AS units_sold,

        COALESCE(
            COUNT(*) FILTER (WHERE oi.status = 'Returned')::numeric
            / NULLIF(COUNT(oi.id), 0),
            0
        ) AS returnRate,

        COALESCE(
            SUM(oi.sale_price - p.cost),
            0
        ) AS profit

    FROM products p
    LEFT JOIN order_items oi
        ON oi.product_id = p.id
        AND oi.created_at >= DATE '2021-06-13'

    GROUP BY p.id, p.name, p.category, p.brand, p.retail_price
)

SELECT
    id,
    name,
    category,
    brand,
    price,
    ROUND(revenue::numeric, 2) AS revenue,
    units_sold AS orders,
    ROUND(returnRate::numeric, 4) AS "returnRate",
    ROUND(profit::numeric, 2) AS profit,

    CASE
        WHEN returnRate >= 0.30 THEN 'HIGH'
        WHEN returnRate >= 0.15 THEN 'MEDIUM'
        ELSE 'LOW'
    END AS risk

FROM product_stats
ORDER BY revenue DESC
LIMIT 1000;
""")
    result=db.execute(query)
    products=[
        dict(row._mapping)
        for row in result
    ]
    return products