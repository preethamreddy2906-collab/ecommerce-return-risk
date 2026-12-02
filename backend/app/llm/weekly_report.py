import json
import os
import re
from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI

load_dotenv()

out = StrOutputParser()
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")

llm = ChatOpenAI(
    model="nvidia/nemotron-3.5-bolt-e4b",
    api_key=NVIDIA_API_KEY or "missing",
    base_url="https://integrate.api.nvidia.com/v1",
    temperature=0,
    timeout=20,
)


def generate_weekly_report(data):
    prompt = f"""
You are a professional e-commerce business analyst.

Analyze the following weekly business data:

{data}

Generate a concise weekly business report with these sections:

1. Overall Performance
2. Top-Performing Products
3. Category Performance
4. Important Observations
5. Actionable Recommendations

STRICT RULES:

- Use ONLY the information provided in the data.
- Do NOT invent numbers, trends, causes, or explanations.
- Do NOT claim that something is "high", "low", "good", or "bad"
  unless the data provides a comparison or benchmark.
- Do NOT infer the cause of returns, cancellations, revenue changes,
  or profit changes.
- Do NOT make claims about product quality, packaging, inventory,
  customer behavior, or pricing unless the data directly supports them.
- Clearly distinguish between observations and recommendations.
- Recommendations must be directly related to the provided metrics.
- If the available data is insufficient to determine something,
  explicitly say that it cannot be determined from the available data.
- Do not repeat the same information unnecessarily.
- Keep the report concise and useful for a merchant.

For example:

GOOD:
"The Suits & Sport Coats category had the highest return rate
among the provided categories at 12.50%."

BAD:
"The high return rate indicates that the category has poor
product quality."

GOOD:
"The report does not contain enough information to determine
the reason for the high return rate."

BAD:
"The high return rate is probably caused by poor sizing."

Return only the report.
"""
    messages = [
        {
            "role": "system",
            "content": "You are a professional e-commerce business analyst."
        },
        {
            "role": "user",
            "content": prompt
        }
    ]
    response=llm.invoke(messages)
    print(response.content)
    return response.content

def generate_weekly_comparision(current_week,previous_week):
    prompt = f"""
    You are a professional e-commerce business analyst.

    Current Week:
    {current_week}

    Previous Week:
    {previous_week}

    Compare the two weeks and generate a concise business report.

    Include:
    1. Overall Performance Changes
    2. Product Performance Changes
    3. Category Performance Changes
    4. Important Observations
    5. Actionable Recommendations

    Use ONLY the provided data.
    Do not invent numbers or causes.
    """
    messages = [
        {
            "role": "system",
            "content": "You are a professional e-commerce business analyst."
        },
        {
            "role": "user",
            "content": prompt
        }
    ]

    response = llm.invoke(messages)

    return response.content


def generate_structured_weekly_report(current_week: dict, previous_week: dict, category_changes: list, attention_items: list) -> dict:
    cur = current_week.get("weekly_metrics", {})
    prev = previous_week.get("weekly_metrics", {})

    fallback_changes = []
    for c in category_changes[:4]:
        rev = float(c.get("revenue") or 0)
        prev_rev = float(c.get("prev_revenue") or 0)
        rr = float(c.get("return_rate") or 0)
        if prev_rev > 0:
            pct = ((rev - prev_rev) / prev_rev) * 100
            direction = "grew" if pct >= 0 else "declined"
            fallback_changes.append(
                f"{c['category']} revenue {direction} {abs(pct):.1f}% to ${rev:,.0f} with a {rr:.1f}% return rate."
            )
        else:
            fallback_changes.append(
                f"{c['category']} generated ${rev:,.0f} in revenue with a {rr:.1f}% return rate."
            )
    if not fallback_changes:
        fallback_changes = ["No category-level changes recorded for this period."]

    cur_rev = float(cur.get("total_revenue") or 0)
    prev_rev = float(prev.get("total_revenue") or 0)
    rev_pct = ((cur_rev - prev_rev) / prev_rev * 100) if prev_rev > 0 else 0.0
    cur_rr = float(cur.get("return_rate") or 0)
    prev_rr = float(prev.get("return_rate") or 0)
    cur_orders = int(cur.get("total_orders") or 0)

    fallback_summary = (
        f"Revenue {'increased' if rev_pct >= 0 else 'decreased'} {abs(rev_pct):.1f}% "
        f"to ${cur_rev:,.0f} across {cur_orders:,} orders compared with the previous week, "
        f"while the return rate moved from {prev_rr:.1f}% to {cur_rr:.1f}%."
    )

    fallback_recs = []
    if attention_items:
        fallback_recs.append(
            f"Audit fulfillment and product listings for {attention_items[0]['name']} due to elevated return rate."
        )
    if category_changes:
        top_cat = max(category_changes, key=lambda x: float(x.get("revenue") or 0))
        fallback_recs.append(
            f"Prioritize inventory and promotions for top-performing category {top_cat['category']} (${float(top_cat['revenue']):,.0f} revenue)."
        )
    fallback_recs.append("Monitor orders flagged with high return probability prior to dispatch.")

    prompt = f"""
You are a professional e-commerce business analyst.
Using ONLY the following verified PostgreSQL metrics, return a valid JSON object with keys:
- "summary": 2 concise sentences summarizing overall revenue, order volume, and return rate vs previous week.
- "changes": array of 3-4 concise bullet strings describing key category and product changes.
- "recommendations": array of 3 concise, actionable recommendation strings grounded in the numbers.

STRICT RULES:
- Use ONLY numbers present in the data below. Do not invent numbers or external causes.
- Return ONLY raw JSON (no markdown fences).

Data:
Current week metrics: {cur}
Previous week metrics: {prev}
Category comparison: {category_changes[:6]}
Products needing attention: {attention_items[:4]}
"""
    try:
        response = llm.invoke([
            {"role": "system", "content": "You are a data-grounded e-commerce analyst. Respond only with valid JSON."},
            {"role": "user", "content": prompt},
        ])
        raw = response.content.strip()
        raw = re.sub(r"^```json\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"^```\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw).strip()
        parsed = json.loads(raw)
        summary = str(parsed.get("summary") or fallback_summary)
        changes = [str(x) for x in parsed.get("changes", []) if str(x).strip()] or fallback_changes
        recommendations = [str(x) for x in parsed.get("recommendations", []) if str(x).strip()] or fallback_recs
        return {
            "summary": summary,
            "changes": changes,
            "recommendations": recommendations,
        }
    except Exception:
        return {
            "summary": fallback_summary,
            "changes": fallback_changes,
            "recommendations": fallback_recs,
        }

