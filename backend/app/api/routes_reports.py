from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..llm.weekly_report import (
    generate_structured_weekly_report,
    generate_weekly_comparision,
)

router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
)

DEFAULT_END_DATE = date(2022, 6, 13)


def _fetch_week_data(start_date: date, end_date: date, db: Session) -> dict:
    query = text("""
        SELECT
            COUNT(DISTINCT oi.order_id) AS total_orders,
            COUNT(oi.id) AS total_items,
            ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS total_revenue,
            ROUND(COALESCE(SUM(oi.sale_price - p.cost), 0)::numeric, 2) AS gross_profit,
            ROUND(COALESCE(SUM(p.cost), 0)::numeric, 2) AS product_cost,
            COUNT(*) FILTER (WHERE oi.status = 'Returned') AS returned,
            COUNT(*) FILTER (WHERE oi.status = 'Cancelled') AS cancelled,
            COALESCE(
                ROUND(
                    COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0
                    / NULLIF(COUNT(oi.id), 0),
                    2
                ),
                0
            ) AS return_rate,
            COALESCE(
                ROUND(
                    (SUM(oi.sale_price) / NULLIF(COUNT(DISTINCT oi.order_id), 0))::numeric,
                    2
                ),
                0
            ) AS aov
        FROM order_items oi
        JOIN products p ON p.id = oi.product_id
        WHERE oi.created_at >= :start_date AND oi.created_at < :end_date;
    """)
    result = db.execute(query, {"start_date": start_date, "end_date": end_date}).first()

    product_query = text("""
        SELECT
            p.id AS product_id,
            p.name AS product_name,
            p.category AS product_category,
            COUNT(oi.id) AS items_sold,
            ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue,
            COUNT(*) FILTER (WHERE oi.status = 'Returned') AS returned_items,
            ROUND(COALESCE(SUM(CASE WHEN oi.status = 'Returned' THEN oi.sale_price ELSE 0 END), 0)::numeric, 2) AS returned_value,
            COALESCE(
                ROUND(
                    COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0
                    / NULLIF(COUNT(oi.id), 0),
                    2
                ),
                0
            ) AS return_rate
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE oi.created_at >= :start_date AND oi.created_at < :end_date
        GROUP BY p.id, p.name, p.category
        ORDER BY revenue DESC
        LIMIT 25;
    """)
    product_result = db.execute(product_query, {"start_date": start_date, "end_date": end_date})

    category_query = text("""
        SELECT
            p.category,
            COUNT(oi.id) AS items_sold,
            ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue,
            COUNT(*) FILTER (WHERE oi.status = 'Returned') AS returned_items,
            COALESCE(
                ROUND(
                    COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0
                    / NULLIF(COUNT(oi.id), 0),
                    2
                ),
                0
            ) AS return_rate
        FROM order_items oi
        JOIN products p ON p.id = oi.product_id
        WHERE oi.created_at >= :start_date AND oi.created_at < :end_date
        GROUP BY p.category
        ORDER BY revenue DESC
        LIMIT 10;
    """)
    category_result = db.execute(category_query, {"start_date": start_date, "end_date": end_date})

    return {
        "weekly_metrics": {k: float(v) if hasattr(v, "as_tuple") else v for k, v in dict(result._mapping).items()},
        "top_products": [{k: float(v) if hasattr(v, "as_tuple") else v for k, v in dict(row._mapping).items()} for row in product_result],
        "top_categories": [{k: float(v) if hasattr(v, "as_tuple") else v for k, v in dict(row._mapping).items()} for row in category_result],
    }


def _pct_change(cur: float, prev: float) -> float:
    if prev == 0:
        return 0.0 if cur == 0 else 100.0
    return round(((cur - prev) / abs(prev)) * 100.0, 1)


@router.get("/weekly")
def weekly_report(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
):
    resolved_end = (end_date + timedelta(days=1)) if end_date else DEFAULT_END_DATE
    resolved_start = start_date if start_date else (resolved_end - timedelta(days=7))
    duration = max(resolved_end - resolved_start, timedelta(days=1))

    current_week = _fetch_week_data(resolved_start, resolved_end, db)
    previous_week = _fetch_week_data(resolved_start - duration, resolved_start, db)

    cur = current_week["weekly_metrics"]
    prev = previous_week["weekly_metrics"]

    cur_rev = float(cur.get("total_revenue") or 0)
    prev_rev = float(prev.get("total_revenue") or 0)
    cur_orders = int(cur.get("total_orders") or 0)
    prev_orders = int(prev.get("total_orders") or 0)
    cur_rr = float(cur.get("return_rate") or 0)
    prev_rr = float(prev.get("return_rate") or 0)
    cur_profit = float(cur.get("gross_profit") or 0)
    prev_profit = float(prev.get("gross_profit") or 0)
    cur_aov = float(cur.get("aov") or 0)
    prev_aov = float(prev.get("aov") or 0)

    metrics = [
        {"label": "Revenue", "value": f"${round(cur_rev):,}", "change": _pct_change(cur_rev, prev_rev)},
        {"label": "Orders", "value": f"{cur_orders:,}", "change": _pct_change(cur_orders, prev_orders)},
        {"label": "Return rate", "value": f"{cur_rr:.1f}%", "change": round(cur_rr - prev_rr, 1), "invertGood": True},
        {"label": "Gross profit", "value": f"${round(cur_profit):,}", "change": _pct_change(cur_profit, prev_profit)},
        {"label": "AOV", "value": f"${round(cur_aov):,}", "change": _pct_change(cur_aov, prev_aov)},
    ]

    prev_cat_map = {c["category"]: float(c.get("revenue") or 0) for c in previous_week["top_categories"]}
    category_changes = [
        {
            **c,
            "prev_revenue": prev_cat_map.get(c["category"], 0.0),
        }
        for c in current_week["top_categories"]
    ]

    attention_query = text("""
        SELECT
            p.name,
            COUNT(oi.id) AS items_sold,
            COUNT(*) FILTER (WHERE oi.status = 'Returned') AS returned_items,
            ROUND(COALESCE(SUM(CASE WHEN oi.status = 'Returned' THEN oi.sale_price ELSE 0 END), 0)::numeric, 2) AS returned_value,
            ROUND(
                COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0
                / NULLIF(COUNT(oi.id), 0),
                1
            ) AS return_rate
        FROM order_items oi
        JOIN products p ON p.id = oi.product_id
        WHERE oi.created_at >= :start_date AND oi.created_at < :end_date
        GROUP BY p.id, p.name
        HAVING COUNT(*) FILTER (WHERE oi.status = 'Returned') > 0
        ORDER BY returned_value DESC, return_rate DESC
        LIMIT 5;
    """)
    attention_rows = db.execute(
        attention_query, {"start_date": resolved_start, "end_date": resolved_end}
    ).mappings().all()

    attention = [
        {
            "name": row["name"],
            "note": f"{float(row['return_rate']):.1f}% return rate ({int(row['returned_items'])}/{int(row['items_sold'])} items); ${float(row['returned_value']):,.0f} returned value.",
        }
        for row in attention_rows
    ]

    narrative = generate_structured_weekly_report(
        current_week=current_week,
        previous_week=previous_week,
        category_changes=category_changes,
        attention_items=attention,
    )

    display_end = resolved_end - timedelta(days=1)
    period_str = f"{resolved_start.strftime('%B %d, %Y')} – {display_end.strftime('%B %d, %Y')}"

    return {
        "period": period_str,
        "summary": narrative["summary"],
        "metrics": metrics,
        "changes": narrative["changes"],
        "attention": attention,
        "recommendations": narrative["recommendations"],
        "generatedAt": date.today().isoformat(),
    }


@router.get("/weekly-comparision")
def weekly_comparision(
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db),
):
    duration = end_date - start_date
    current_week = _fetch_week_data(start_date, end_date, db)
    previous_week = _fetch_week_data(start_date - duration, start_date, db)
    report = generate_weekly_comparision(current_week, previous_week)
    return {
        "current_week": current_week,
        "previous_week": previous_week,
        "report": report,
    }
    

