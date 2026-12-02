from datetime import date, datetime
from decimal import Decimal
import json
import os
import re

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from sqlalchemy import text
from sqlalchemy.orm import Session

from .prompts import CORRECTION_PROMPT, SQL_PROMPT, VALIDATION_PROMPT

load_dotenv()

HF_TOKEN = os.getenv("HF_TOKEN")

llm = ChatOpenAI(
    model="meta-llama/Llama-3.1-8B-Instruct",
    api_key=HF_TOKEN,
    base_url="https://router.huggingface.co/v1",
    temperature=0,
    timeout=25,
)

prompt = ChatPromptTemplate.from_template(SQL_PROMPT)
chain = prompt | llm

correction_prompt = ChatPromptTemplate.from_template(CORRECTION_PROMPT)
correction_chain = correction_prompt | llm

validation_prompt = ChatPromptTemplate.from_template(VALIDATION_PROMPT)
validation_chain = validation_prompt | llm


def _json_safe(val):
    if isinstance(val, Decimal):
        return round(float(val), 4)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    return val


def clean_sql(sql: str) -> str:
    if hasattr(sql, "content"):
        sql = sql.content
    sql = str(sql).strip()
    sql = re.sub(r"```sql", "", sql, flags=re.IGNORECASE)
    sql = re.sub(r"```", "", sql)
    return sql.strip()


def validate_sql(sql: str):
    normalized = sql.strip().lower()
    if not (normalized.startswith("select") or normalized.startswith("with")):
        return False
    dangerous_keywords = ["insert", "update", "delete", "drop", "alter", "truncate", "create", "grant", "revoke"]
    for keyword in dangerous_keywords:
        if re.search(rf"\b{keyword}\b", normalized):
            return False
    return True


def validate_sql_semantics(question: str, sql: str):
    response = validation_chain.invoke({"question": question, "sql": sql})
    content = response.content.strip()
    content = re.sub(r"^```json\s*", "", content, flags=re.IGNORECASE)
    content = re.sub(r"^```\s*", "", content)
    content = re.sub(r"\s*```$", "", content).strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {"valid": True, "reason": ""}


def _summarize_answer(question: str, rows: list[dict]) -> str:
    if not rows:
        return "No matching records were found for that query."
    try:
        preview = rows[:10]
        res = llm.invoke([
            {"role": "system", "content": "Summarize the SQL query results in 1-2 concise sentences using ONLY the provided rows. Do not invent numbers."},
            {"role": "user", "content": f"Question: {question}\nRows: {json.dumps(preview)}"},
        ])
        text_ans = res.content.strip()
        if text_ans:
            return text_ans
    except Exception:
        pass
    first = rows[0]
    summary_parts = [f"{k}: {v}" for k, v in list(first.items())[:4]]
    return f"Found {len(rows)} row(s). Top result — {', '.join(summary_parts)}."


def _fallback_sql_for_question(question: str) -> str:
    q = question.lower()

    if "loss" in q or "losses" in q or "lost" in q:
        return """
SELECT
    p.name AS product,
    p.category,
    COUNT(*) FILTER (WHERE oi.status IN ('Returned', 'Cancelled')) AS lost_items,
    ROUND(COALESCE(SUM(CASE WHEN oi.status IN ('Returned', 'Cancelled') THEN oi.sale_price ELSE 0 END), 0)::numeric, 2) AS returned_value,
    ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS total_revenue
FROM order_items oi
JOIN products p ON p.id = oi.product_id
GROUP BY p.id, p.name, p.category
ORDER BY returned_value DESC
LIMIT 10;
""".strip()

    if "categor" in q:
        return """
SELECT
    p.category,
    COUNT(DISTINCT oi.order_id) AS orders,
    COUNT(oi.id) AS items_sold,
    ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue,
    ROUND(COALESCE(SUM(oi.sale_price - p.cost), 0)::numeric, 2) AS gross_profit,
    ROUND(COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0 / NULLIF(COUNT(oi.id), 0), 2) AS return_rate_pct
FROM order_items oi
JOIN products p ON p.id = oi.product_id
GROUP BY p.category
ORDER BY revenue DESC
LIMIT 10;
""".strip()

    if "brand" in q:
        return """
SELECT
    COALESCE(p.brand, 'Unknown') AS brand,
    COUNT(oi.id) AS items_sold,
    ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue,
    ROUND(COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0 / NULLIF(COUNT(oi.id), 0), 2) AS return_rate_pct
FROM order_items oi
JOIN products p ON p.id = oi.product_id
GROUP BY p.brand
ORDER BY revenue DESC
LIMIT 10;
""".strip()

    if "customer" in q or "user" in q or "buyer" in q:
        return """
SELECT
    u.user_id,
    u.first_name || ' ' || u.last_name AS customer,
    COUNT(DISTINCT oi.order_id) AS orders,
    ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue,
    ROUND(COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0 / NULLIF(COUNT(oi.id), 0), 2) AS return_rate_pct
FROM users u
JOIN order_items oi ON oi.user_id = u.user_id
GROUP BY u.user_id, u.first_name, u.last_name
ORDER BY revenue DESC
LIMIT 10;
""".strip()

    if ("high revenue" in q or "revenue" in q) and ("return" in q or "risk" in q):
        return """
SELECT
    p.name AS product,
    p.category,
    COUNT(oi.id) AS items_sold,
    ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue,
    ROUND(COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0 / NULLIF(COUNT(oi.id), 0), 2) AS return_rate_pct
FROM order_items oi
JOIN products p ON p.id = oi.product_id
GROUP BY p.id, p.name, p.category
HAVING COUNT(oi.id) >= 10
   AND COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0 / NULLIF(COUNT(oi.id), 0) >= 15
ORDER BY revenue DESC
LIMIT 10;
""".strip()

    if "return" in q:
        date_filter = ""
        if "last month" in q or "month" in q:
            date_filter = "WHERE oi.created_at >= DATE '2022-05-13' AND oi.created_at < DATE '2022-06-13'"
        return f"""
SELECT
    p.name AS product,
    p.category,
    COUNT(oi.id) AS total_items,
    COUNT(*) FILTER (WHERE oi.status = 'Returned') AS returned_items,
    ROUND(COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0 / NULLIF(COUNT(oi.id), 0), 2) AS return_rate_pct
FROM order_items oi
JOIN products p ON p.id = oi.product_id
{date_filter}
GROUP BY p.id, p.name, p.category
HAVING COUNT(oi.id) >= 5
ORDER BY return_rate_pct DESC, returned_items DESC
LIMIT 10;
""".strip()

    if "month" in q or "trend" in q or "over time" in q:
        return """
SELECT
    TO_CHAR(DATE_TRUNC('month', oi.created_at), 'YYYY-MM') AS month,
    COUNT(DISTINCT oi.order_id) AS orders,
    ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue
FROM order_items oi
GROUP BY 1
ORDER BY 1 DESC
LIMIT 12;
""".strip()

    return """
SELECT
    p.name AS product,
    p.category,
    COUNT(oi.id) AS items_sold,
    ROUND(COALESCE(SUM(oi.sale_price), 0)::numeric, 2) AS revenue,
    ROUND(COALESCE(SUM(oi.sale_price - p.cost), 0)::numeric, 2) AS gross_profit,
    ROUND(COUNT(*) FILTER (WHERE oi.status = 'Returned') * 100.0 / NULLIF(COUNT(oi.id), 0), 2) AS return_rate_pct
FROM order_items oi
JOIN products p ON p.id = oi.product_id
GROUP BY p.id, p.name, p.category
ORDER BY revenue DESC
LIMIT 10;
""".strip()


def generate_sql(question: str) -> tuple[str, bool]:
    try:
        for _ in range(3):
            response = chain.invoke({"question": question})
            sql = clean_sql(response.content)
            if validate_sql(sql):
                return sql, True
    except Exception:
        return _fallback_sql_for_question(question), False
    return _fallback_sql_for_question(question), False


def execute_sql(question: str, db: Session):
    sql, used_llm = generate_sql(question)
    if not used_llm:
        result = db.execute(text(sql))
        raw_rows = result.mappings().all()
        rows = [{k: _json_safe(v) for k, v in dict(row).items()} for row in raw_rows]
        first = rows[0] if rows else {}
        summary_parts = [f"{k.replace('_', ' ')}: {v}" for k, v in list(first.items())[:4]]
        answer = (
            f"Analyzed {len(rows)} record(s) from the database. Top result — {', '.join(summary_parts)}."
            if rows
            else "No matching records were found for that query."
        )
        return {
            "question": question,
            "sql": sql,
            "result": rows,
            "answer": answer,
            "attempts": 1,
        }

    max_attempts = 3
    for attempt in range(max_attempts):
        try:
            report = validate_sql_semantics(question, sql)
        except Exception:
            report = {"valid": True, "reason": ""}

        if not report.get("valid", True):
            if attempt == max_attempts - 1:
                raise ValueError(
                    f"SQL agent failed semantic validation after {max_attempts} attempts.\nReason: {report.get('reason', '')}"
                )
            response = correction_chain.invoke({
                "question": question,
                "sql": sql,
                "error": report.get("reason", ""),
            })
            sql = clean_sql(response)
            if not validate_sql(sql):
                raise ValueError("LLM generated unsafe SQL during semantic correction.")
            continue

        try:
            result = db.execute(text(sql))
            raw_rows = result.mappings().all()
            rows = [{k: _json_safe(v) for k, v in dict(row).items()} for row in raw_rows]
            answer = _summarize_answer(question, rows)

            return {
                "question": question,
                "sql": sql,
                "result": rows,
                "answer": answer,
                "attempts": attempt + 1,
            }
        except Exception as e:
            db.rollback()
            error = str(e)
            if attempt == max_attempts - 1:
                raise ValueError(
                    f"SQL agent failed after {max_attempts} attempts.\nLast error: {error}"
                )
            response = correction_chain.invoke({
                "question": question,
                "sql": sql,
                "error": error,
            })
            sql = clean_sql(response)
            if not validate_sql(sql):
                raise ValueError("LLM generated unsafe SQL during execution correction.")
    raise ValueError("SQL agent failed")
    


            


