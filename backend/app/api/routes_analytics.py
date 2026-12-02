from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database.connection import get_db

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
)

# Dataset latest full day is 2022-06-12; upper bound is exclusive (< 2022-06-13)
DATASET_END_DATE = date(2022, 6, 13)


def _resolve_date_window(
    range_name: str,
    start_date: Optional[date],
    end_date: Optional[date],
) -> tuple[date, date, date, date, bool]:
    if range_name == "Custom" and start_date and end_date:
        cur_start = start_date
        cur_end = end_date + timedelta(days=1)
        span = max(cur_end - cur_start, timedelta(days=1))
        return cur_start, cur_end, cur_start - span, cur_start, (cur_end - cur_start).days <= 1

    if range_name == "Today":
        cur_end = DATASET_END_DATE
        cur_start = cur_end - timedelta(days=1)
        prev_start = cur_start - timedelta(days=1)
        return cur_start, cur_end, prev_start, cur_start, True

    if range_name == "Last 7 days":
        days = 7
    elif range_name == "Custom":
        days = 90
    else:
        days = 30

    cur_end = DATASET_END_DATE
    cur_start = cur_end - timedelta(days=days)
    prev_start = cur_start - timedelta(days=days)
    return cur_start, cur_end, prev_start, cur_start, False


def _pct_change(current: float, previous: float) -> float:
    if previous == 0:
        return 0.0 if current == 0 else 100.0
    return round(((current - previous) / abs(previous)) * 100.0, 1)


def _format_currency(value: float) -> str:
    return f"${round(value):,}"


@router.get("/dashboard")
def dashboard_analytics(
    range: str = Query("Last 30 days"),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
):
    cur_start, cur_end, prev_start, prev_end, hourly = _resolve_date_window(
        range, start_date, end_date
    )

    kpi_query = text("""
        WITH period_items AS (
            SELECT
                CASE
                    WHEN oi.created_at >= :cur_start AND oi.created_at < :cur_end THEN 'current'
                    ELSE 'previous'
                END AS period,
                oi.order_id,
                oi.product_id,
                oi.user_id,
                oi.status,
                oi.sale_price,
                p.cost
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.created_at >= :prev_start AND oi.created_at < :cur_end
        ),
        prod_risk AS (
            SELECT
                oi.product_id,
                COUNT(*) FILTER (WHERE oi.status = 'Returned')::numeric / NULLIF(COUNT(*), 0) AS rr
            FROM order_items oi
            WHERE oi.product_id IN (SELECT DISTINCT product_id FROM period_items)
            GROUP BY oi.product_id
        ),
        order_flags AS (
            SELECT
                pi.period,
                pi.order_id,
                BOOL_OR(pi.status = 'Returned' OR COALESCE(pr.rr, 0) >= 0.25) AS is_high_risk
            FROM period_items pi
            LEFT JOIN prod_risk pr ON pr.product_id = pi.product_id
            GROUP BY pi.period, pi.order_id
        ),
        agg AS (
            SELECT
                pi.period,
                COALESCE(SUM(pi.sale_price), 0) AS revenue,
                COUNT(DISTINCT pi.order_id) AS orders,
                COUNT(*) AS total_items,
                COUNT(*) FILTER (WHERE pi.status = 'Returned') AS returned_items,
                COALESCE(SUM(pi.sale_price - pi.cost), 0) AS profit
            FROM period_items pi
            GROUP BY pi.period
        ),
        risk_agg AS (
            SELECT
                period,
                COUNT(*) FILTER (WHERE is_high_risk) AS high_risk_orders
            FROM order_flags
            GROUP BY period
        )
        SELECT
            a.period,
            a.revenue,
            a.orders,
            a.total_items,
            a.returned_items,
            a.profit,
            COALESCE(r.high_risk_orders, 0) AS high_risk_orders
        FROM agg a
        LEFT JOIN risk_agg r ON r.period = a.period
    """)

    kpi_rows = db.execute(
        kpi_query,
        {"cur_start": cur_start, "cur_end": cur_end, "prev_start": prev_start},
    ).mappings().all()

    by_period = {r["period"]: dict(r) for r in kpi_rows}
    cur = by_period.get("current", {})
    prev = by_period.get("previous", {})

    cur_rev = float(cur.get("revenue") or 0)
    prev_rev = float(prev.get("revenue") or 0)
    cur_orders = int(cur.get("orders") or 0)
    prev_orders = int(prev.get("orders") or 0)
    cur_items = int(cur.get("total_items") or 0)
    prev_items = int(prev.get("total_items") or 0)
    cur_ret = int(cur.get("returned_items") or 0)
    prev_ret = int(prev.get("returned_items") or 0)
    cur_rr = (cur_ret / cur_items * 100.0) if cur_items > 0 else 0.0
    prev_rr = (prev_ret / prev_items * 100.0) if prev_items > 0 else 0.0
    cur_profit = float(cur.get("profit") or 0)
    prev_profit = float(prev.get("profit") or 0)
    cur_risk = int(cur.get("high_risk_orders") or 0)
    prev_risk = int(prev.get("high_risk_orders") or 0)

    kpis = [
        {
            "key": "revenue",
            "label": "Total revenue",
            "value": _format_currency(cur_rev),
            "change": _pct_change(cur_rev, prev_rev),
        },
        {
            "key": "orders",
            "label": "Total orders",
            "value": f"{cur_orders:,}",
            "change": _pct_change(cur_orders, prev_orders),
        },
        {
            "key": "returns",
            "label": "Return rate",
            "value": f"{cur_rr:.1f}%",
            "change": round(cur_rr - prev_rr, 1),
            "invertGood": True,
        },
        {
            "key": "profit",
            "label": "Gross profit",
            "value": _format_currency(cur_profit),
            "change": _pct_change(cur_profit, prev_profit),
        },
        {
            "key": "risk",
            "label": "High-risk orders",
            "value": f"{cur_risk:,}",
            "change": _pct_change(cur_risk, prev_risk),
            "invertGood": True,
        },
    ]

    if hourly:
        series_query = text("""
            WITH buckets AS (
                SELECT generate_series(
                    CAST(:cur_start AS timestamp),
                    CAST(:cur_end AS timestamp) - INTERVAL '1 hour',
                    INTERVAL '1 hour'
                ) AS bucket
            ),
            agg AS (
                SELECT
                    DATE_TRUNC('hour', oi.created_at) AS bucket,
                    COALESCE(SUM(oi.sale_price), 0) AS revenue,
                    COUNT(DISTINCT oi.order_id) AS orders,
                    COALESCE(SUM(oi.sale_price - p.cost), 0) AS profit,
                    COALESCE(
                        COUNT(*) FILTER (WHERE oi.status = 'Returned')::numeric
                        / NULLIF(COUNT(oi.id), 0),
                        0
                    ) AS return_rate
                FROM order_items oi
                JOIN products p ON p.id = oi.product_id
                WHERE oi.created_at >= :cur_start AND oi.created_at < :cur_end
                GROUP BY 1
            )
            SELECT
                TO_CHAR(b.bucket, 'HH24:00') AS date,
                ROUND(COALESCE(a.revenue, 0)::numeric, 2) AS revenue,
                COALESCE(a.orders, 0) AS orders,
                ROUND(COALESCE(a.profit, 0)::numeric, 2) AS profit,
                ROUND(COALESCE(a.return_rate, 0)::numeric, 4) AS "returnRate"
            FROM buckets b
            LEFT JOIN agg a ON a.bucket = b.bucket
            ORDER BY b.bucket
        """)
    else:
        series_query = text("""
            WITH buckets AS (
                SELECT generate_series(
                    CAST(:cur_start AS date),
                    CAST(:cur_end AS date) - INTERVAL '1 day',
                    INTERVAL '1 day'
                )::date AS bucket
            ),
            agg AS (
                SELECT
                    oi.created_at::date AS bucket,
                    COALESCE(SUM(oi.sale_price), 0) AS revenue,
                    COUNT(DISTINCT oi.order_id) AS orders,
                    COALESCE(SUM(oi.sale_price - p.cost), 0) AS profit,
                    COALESCE(
                        COUNT(*) FILTER (WHERE oi.status = 'Returned')::numeric
                        / NULLIF(COUNT(oi.id), 0),
                        0
                    ) AS return_rate
                FROM order_items oi
                JOIN products p ON p.id = oi.product_id
                WHERE oi.created_at >= :cur_start AND oi.created_at < :cur_end
                GROUP BY 1
            )
            SELECT
                TO_CHAR(b.bucket, 'DD Mon') AS date,
                ROUND(COALESCE(a.revenue, 0)::numeric, 2) AS revenue,
                COALESCE(a.orders, 0) AS orders,
                ROUND(COALESCE(a.profit, 0)::numeric, 2) AS profit,
                ROUND(COALESCE(a.return_rate, 0)::numeric, 4) AS "returnRate"
            FROM buckets b
            LEFT JOIN agg a ON a.bucket = b.bucket
            ORDER BY b.bucket
        """)

    series_rows = db.execute(
        series_query, {"cur_start": cur_start, "cur_end": cur_end}
    ).mappings().all()

    series = [
        {
            "date": r["date"],
            "revenue": float(r["revenue"]),
            "orders": int(r["orders"]),
            "profit": float(r["profit"]),
            "returnRate": float(r["returnRate"]),
        }
        for r in series_rows
    ]

    products_query = text("""
        WITH prod_period AS (
            SELECT
                p.id,
                p.name,
                p.category,
                COALESCE(p.brand, 'Unknown') AS brand,
                COALESCE(SUM(oi.sale_price), 0) AS revenue,
                COUNT(oi.id) AS orders,
                COUNT(*) FILTER (WHERE oi.status = 'Returned') AS returned_count,
                COALESCE(
                    COUNT(*) FILTER (WHERE oi.status = 'Returned')::numeric
                    / NULLIF(COUNT(oi.id), 0),
                    0
                ) AS return_rate,
                COALESCE(SUM(oi.sale_price - p.cost), 0) AS profit,
                COALESCE(
                    SUM(CASE WHEN oi.status IN ('Returned', 'Cancelled') THEN oi.sale_price ELSE 0 END),
                    0
                ) AS realized_loss
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.created_at >= :cur_start AND oi.created_at < :cur_end
            GROUP BY p.id, p.name, p.category, p.brand
        ),
        enriched AS (
            SELECT
                id::text AS id,
                name,
                category,
                brand,
                ROUND(revenue::numeric, 2) AS revenue,
                orders,
                ROUND(return_rate::numeric, 4) AS "returnRate",
                ROUND(profit::numeric, 2) AS profit,
                ROUND(((returned_count + 0.25) / (orders + 2.0))::numeric, 3) AS "returnProbability",
                ROUND(
                    GREATEST(
                        realized_loss,
                        revenue * return_rate
                    )::numeric,
                    2
                ) AS "potentialLoss",
                CASE
                    WHEN return_rate >= 0.30 THEN 'HIGH'
                    WHEN return_rate >= 0.15 THEN 'MEDIUM'
                    ELSE 'LOW'
                END AS risk
            FROM prod_period
        ),
        top_rev AS (
            SELECT * FROM enriched ORDER BY revenue DESC LIMIT 12
        ),
        top_risk AS (
            SELECT * FROM enriched WHERE risk <> 'LOW' ORDER BY "potentialLoss" DESC, revenue DESC LIMIT 6
        )
        SELECT DISTINCT ON (id) *
        FROM (
            SELECT * FROM top_rev
            UNION ALL
            SELECT * FROM top_risk
        ) combined
        ORDER BY id, revenue DESC
    """)

    prod_rows = db.execute(
        products_query, {"cur_start": cur_start, "cur_end": cur_end}
    ).mappings().all()

    products = sorted(
        [
            {
                "id": r["id"],
                "name": r["name"],
                "category": r["category"],
                "brand": r["brand"],
                "revenue": float(r["revenue"]),
                "orders": int(r["orders"]),
                "returnRate": float(r["returnRate"]),
                "profit": float(r["profit"]),
                "returnProbability": float(r["returnProbability"]),
                "potentialLoss": float(r["potentialLoss"]),
                "risk": r["risk"],
            }
            for r in prod_rows
        ],
        key=lambda x: x["revenue"],
        reverse=True,
    )

    return {
        "kpis": kpis,
        "series": series,
        "products": products,
    }

@router.get("/customers")
def customer_analytics(db:Session=Depends(get_db)):
    query=text(
        """
SELECT u.user_id,u.first_name,u.last_name,
COUNT(o.order_id) AS total_orders,
COUNT(*) FILTER(
    WHERE o.status='Returned'
)AS returned_orders,

COUNT(*) FILTER(
    WHERE o.status='Cancelled'
)AS cancelled_orders,

COUNT(*) FILTER(
    WHERE o.status='Complete'
)AS successful_orders,

ROUND(
COUNT(*) FILTER(
    WHERE o.status='Returned'
    )*100
    /
    NULLIF(COUNT(o.order_id),0),2
)AS return_rate

FROM users u
LEFT JOIN orders o
ON u.user_id=o.user_id
GROUP BY(u.user_id,u.first_name,u.last_name)
ORDER BY u.user_id
LIMIT 100
"""
    ) 
    result=db.execute(query)
    return [
        dict(row._mapping) for row in result
    ]



@router.get("/products")
def product_analytics(db:Session=Depends(get_db)):
    query=text(
        """
    SELECT p.id AS product_id,p.name,p.category,p.brand,p.cost,p.retail_price,
    COUNT(oi.id) AS total_items_sold,
    COUNT(*) FILTER(
        WHERE oi.status='Returned'
        )AS returned,

    COUNT(*) FILTER(
        WHERE oi.status='Cancelled'
    )as cancelled,

    COUNT(*)FILTER(
        WHERE oi.status='Complete'
    )as successful,

    COALESCE(
        SUM(oi.sale_price),0
    )AS total_revenue,

    ROUND(
        COUNT(*) FILTER(
            WHERE oi.status='Returned'
        ) * 100.0
        /
        NULLIF(COUNT(oi.id),0),2
    )as return_rate

    FROM products p
    LEFT JOIN order_items oi
    ON p.id=oi.product_id

    GROUP BY p.id,p.name,p.category,p.brand,p.cost,p.retail_price
    ORDER BY total_revenue DESC
    LIMIT 100    
"""
    )  
    result=db.execute(query)
    return [
        dict(row._mapping)
        for row in result
    ]

@router.get("/categories")
def category_analysis(db:Session=Depends(get_db)):
    query=text(
        """
    SELECT p.category,
    COUNT(oi.id) AS total_items_sold,
    COUNT(*) FILTER (
                WHERE oi.status = 'Returned'
            ) AS returned,

            COUNT(*) FILTER (
                WHERE oi.status = 'Cancelled'
            ) AS cancelled,

            COALESCE(
                SUM(oi.sale_price),
                0
            ) AS total_revenue,

            ROUND(
                COUNT(*) FILTER (
                    WHERE oi.status = 'Returned'
                ) * 100.0
                / NULLIF(COUNT(oi.id), 0),
                2
            ) AS return_rate

        FROM products p

        LEFT JOIN order_items oi
            ON p.id = oi.product_id

        GROUP BY p.category

        ORDER BY total_revenue DESC
    """
    )
    result=db.execute(query)
    return[
        dict(row._mapping)
        for row in result
    ]


@router.get("/revenue")
def revenue_analytics(db:Session=Depends(get_db)):
    query=text(
        """
        SELECT DATE_TRUNC('month',oi.created_at)AS month,
        COUNT(DISTINCT oi.order_id) AS total_orders,
        COUNT(oi.id) AS total_items_sold,
        COALESCE(
        SUM(oi.sale_price),0
        )AS total_revenue
        FROM order_items oi
        GROUP BY DATE_TRUNC('month',oi.created_at)
        ORDER BY month;        
        """
    )

    result=db.execute(query)
    return[
        dict(row._mapping)
        for row in result
    ]




