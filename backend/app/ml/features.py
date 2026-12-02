from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import datetime,date


from ..database.connection import get_db

# def get_features(user_id,product_id,order_id,sale_price,db):
#     #Customer return ratio

#     query=text("""
#         ROUND((SELECT COUNT(*)
#         FROM order_items
#         WEHERE user_id=:user_id AND status='Returned')
#         /
#         (SELECT COUNT(*)
#         FROM order_items
#         WHERE user_id=:user_id
#         ),2)
# """)


#     #Product Return ratio

#     query=text("""
#             ROUND((SELECT COUNT(*)
#             FROM order_items
#             WEHERE product_id=:product_id AND status='Returned')
#             /
#             (SELECT COUNT(*)
#             FROM order_items
#             WHERE product_id=:product_id
#             ),2)
#     """)

#     # Product Total Orders

#     query=text("""
#             SELECT COUNT(*)
#             FROM order_items
#             WHERE product_id=:product_id
#     """)

#     # PRoduct Total cancel
#     query=text("""
#         SELECT COUNT(*)
#         FROM order_items
#         WEHERE product_id=:product_id AND status='Canclled';
#         """)

#     # PRoduct Total Return
#     query=text("""
#             SELECT COUNT(*)
#             FROM order_items
#             WEHERE product_id=:product_id AND status='Returned';
#             """)   

#     # Product total Success
#     query=text("""
#             SELECT COUNT(*)
#             FROM order_items
#             WEHERE product_id=:product_id AND status='Complete';
#             """) 

#     # Product_loss_ratio
#     query=text("""
#             SELECT COUNT(*)
#             FROM order_items
#             WHERE product_id=:product_id AND status IN ('Returned','Cancelled'),
#              /
#               SELECT COUNT(*)
#               FROM order_items
#               WHERE product_id:=product_id;
#     """)

#     # Product Success Ratio
#     query=text("""
#             (SELECT COUNT(*)
#             FROM order_items
#             WEHERE product_id=:product_id AND status='Complete';
#             )        
#             /
#             (
#             SELECT COUNT(*)
#             FROM order_items
#             WHERE product_id=:product_id; 
#             )
# """)
#     # Product_Return_days_Avg_3  

#     query=text(
#         """
#             SELECT AVG(Return_days) OVER(
#             PARTITION BY product_id
#             ORDER BY created_at
#             ROWS BETWEEN 3 PRECEEDING AND 1 PRECEEDING
#             ) AS Product_Return_days_Avg_3
#             FROM order_items;
# """
#     )
#     #  9   Product_Return_days_Avg_all

#     query=text("""
#             SELECT AVG(Return_days)
#             OVER (
#         PARTITION BY product_id
#         ORDER BY created_at
#         ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
#     ) AS Product_Return_days_Avg_all

# FROM order_items oi;
# """)

#     # User Total Order
#     query=text("""
#         SELECT COUNT(*)
#         FROM order_items
#         WHERE user_id=:user_id
# """)

#     # USer Total Cancel
#     query=text("""
#             SELECT COUNT(*)
#             FROM order_items
#             WHERE user_id=:user_id AND status='Cancelled'
#     """)

#     # User total Return
#     query=text("""
#             SELECT COUNT(*)
#             FROM order_items
#             WHERE user_id=:user_id  AND status='Returned'
#     """)

#     # User Total Success
#     query=text("""
#             SELECT COUNT(*)
#             FROM order_items
#             WHERE user_id=:user_id AND status='Complete'
#     """)

# #      User_return_days_Avg_3      

#     query=text("""
#     SELECT  AVG(Return_days)
#     OVER (
#         PARTITION BY user_id
#         ORDER BY created_at
#         ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
#     ) AS User_Return_days_Avg_3

#     FROM order_items;

# """)
# #  15  User_return_days_Avg_all    

#     query=text("""
#         SELECT  AVG(Return_days)
#         OVER (
#             PARTITION BY user_id
#             ORDER BY created_at
#             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
#         ) AS User_Return_days_Avg_all
    
#         FROM order_items;
    
#     """)
# #  16  User_loss_ratio   
#     query=text("""
#                 (SELECT COUNT(*)
#                 FROM order_items
#                 WHERE user_id=:user_id AND status IN ('Returned','Cancelled')
#                 /
#                 SELECT COUNT(*)
#                 FROM order_items
#                 WHERE user_id:=user_id;
#                 )
#         """)


# #  17  User_Success_ratio   
#     curr_date=datetime.now()
#     order_month=curr_date.month
#     order_day=curr_date.day
#     order_hour=curr_date.hour

#     # country
#     query=("""
#         SELECT country
#         FROM users
#         WHERE user_id=:user_id
# """)

#     # gender
#     query("""
#         SELECT gender 
#         FROM users
#         WHERE user_id=:user_id
# """)

#     # age
#     query=("""
#         SELECT age 
#         FROM users
#         WHERE user_id=:user_id
# """)


#     #traffic_source
#     query=("""
#         SELECT traffic_source 
#         FROM users
#         WHERE user_id=:user_id
# """)

#     # acc_age
#     query=("""
#         SELECT created_at
#         FROM users
#         WHERE user_id=:user_id
# """)

#     #product_Cat
#     query=("""
#         SELECT category 
#         FROM products
#         WHERE id=:product_id
# """)

#     # product_brand
#     query=("""
#             SELECT brand 
#             FROM products
#             WHERE id=:product_id
#     """)

#     # Dept
#     query=("""
#                 SELECT department 
#                 FROM products
#                 WHERE id=:product_id
#         """)


#     # sale_price

#     # num_of_items
#     num_of_items=1

#     # UserCat_loss_ratio


#     query=text("""
#         WITH user_cat_features AS (
#     SELECT
#         oi.*,

#         ROW_NUMBER() OVER (
#             PARTITION BY user_id, product_category
#             ORDER BY created_at, id
#         ) - 1 AS UserCat_total_orders,

#         SUM(
#             CASE
#                 WHEN status = 'Cancelled' THEN 1
#                 ELSE 0
#             END
#         ) OVER (
#             PARTITION BY user_id, product_category
#             ORDER BY created_at, id
#             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
#         ) AS UserCat_total_cancel,

#         SUM(
#             CASE
#                 WHEN status = 'Returned' THEN 1
#                 ELSE 0
#             END
#         ) OVER (
#             PARTITION BY user_id, product_category
#             ORDER BY created_at, id
#             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
#         ) AS UserCat_total_return,

#         SUM(
#             CASE
#                 WHEN status = 'Complete' THEN 1
#                 ELSE 0
#             END
#         ) OVER (
#             PARTITION BY user_id, product_category
#             ORDER BY created_at, id
#             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
#         ) AS UserCat_total_success

#     FROM order_items oi
# )

# SELECT
#     *,
    

#     COALESCE(
#         (UserCat_total_cancel + UserCat_total_return)::numeric
#         / NULLIF(UserCat_total_orders, 0),
#         0
#     ) AS UserCat_loss_ratio,


#     COALESCE(
#         UserCat_total_success::numeric
#         / NULLIF(UserCat_total_orders, 0),
#         0
#     ) AS UserCat_Success_ratio

# FROM user_cat_features
# ORDER BY user_id, product_category, created_at, id;
#     """)

#     # UserCat_Success_ratio

#     query=text("""
#             WITH user_cat_features AS (
#     SELECT
#         oi.*,

#         ROW_NUMBER() OVER (
#             PARTITION BY user_id, product_category
#             ORDER BY created_at, id
#         ) - 1 AS UserCat_total_orders,

#         SUM(
#             CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END
#         ) OVER (
#             PARTITION BY user_id, product_category
#             ORDER BY created_at, id
#             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
#         ) AS UserCat_total_cancel,

#         SUM(
#             CASE WHEN status = 'Returned' THEN 1 ELSE 0 END
#         ) OVER (
#             PARTITION BY user_id, product_category
#             ORDER BY created_at, id
#             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
#         ) AS UserCat_total_return,

#         SUM(
#             CASE WHEN status = 'Complete' THEN 1 ELSE 0 END
#         ) OVER (
#             PARTITION BY user_id, product_category
#             ORDER BY created_at, id
#             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
#         ) AS UserCat_total_success

#     FROM order_items oi
# )

# SELECT
#     *,
    
#     COALESCE(
#         (UserCat_total_cancel + UserCat_total_return)::numeric
#         / NULLIF(UserCat_total_orders, 0),
#         0
#     ) AS UserCat_loss_ratio,

#     COALESCE(
#         UserCat_total_success::numeric
#         / NULLIF(UserCat_total_orders, 0),
#         0
#     ) AS UserCat_Success_ratio

# FROM user_cat_features;
#     """)

from sqlalchemy import text
from sqlalchemy.orm import Session


def get_features(
    user_id: int,
    product_id: int,
    order_id: int,
    sale_price: float,
    db: Session,
):
    query = text("""
        WITH target AS (
            SELECT
                oi.id,
                oi.order_id,
                oi.user_id,
                oi.product_id,
                oi.created_at,
                oi.sale_price,
                u.country,
                u.gender,
                u.age,
                u.traffic_source,
                u.created_at AS user_created_at,
                p.category AS product_category,
                p.brand AS product_brand,
                p.department AS dept
            FROM order_items oi
            JOIN users u ON u.user_id = oi.user_id
            JOIN products p ON p.id = oi.product_id
            WHERE oi.user_id = :user_id
              AND oi.product_id = :product_id
              AND oi.order_id = :order_id
            ORDER BY oi.id
            LIMIT 1
        ),
        prod_prior AS (
            SELECT
                oi.status,
                oi.created_at,
                oi.returned_at,
                oi.id
            FROM order_items oi
            CROSS JOIN target t
            WHERE oi.product_id = :product_id
              AND (oi.created_at, oi.id) < (t.created_at, t.id)
        ),
        prod_last3 AS (
            SELECT
                EXTRACT(EPOCH FROM (returned_at - created_at)) / 86400.0 AS ret_days
            FROM prod_prior
            ORDER BY created_at DESC, id DESC
            LIMIT 3
        ),
        prod_stats AS (
            SELECT
                COUNT(*) AS total_orders,
                COUNT(*) FILTER (WHERE status = 'Cancelled') AS total_cancel,
                COUNT(*) FILTER (WHERE status = 'Returned') AS total_return,
                COUNT(*) FILTER (WHERE status = 'Complete') AS total_success,
                COALESCE(AVG(EXTRACT(EPOCH FROM (returned_at - created_at)) / 86400.0), 0) AS avg_ret_all,
                COALESCE((SELECT AVG(ret_days) FROM prod_last3), 0) AS avg_ret_3
            FROM prod_prior
        ),
        user_prior AS (
            SELECT
                oi.status,
                oi.created_at,
                oi.returned_at,
                oi.id,
                p.category AS product_category
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            CROSS JOIN target t
            WHERE oi.user_id = :user_id
              AND (oi.created_at, oi.id) < (t.created_at, t.id)
        ),
        user_last3 AS (
            SELECT
                EXTRACT(EPOCH FROM (returned_at - created_at)) / 86400.0 AS ret_days
            FROM user_prior
            ORDER BY created_at DESC, id DESC
            LIMIT 3
        ),
        user_stats AS (
            SELECT
                COUNT(*) AS total_orders,
                COUNT(*) FILTER (WHERE status = 'Cancelled') AS total_cancel,
                COUNT(*) FILTER (WHERE status = 'Returned') AS total_return,
                COUNT(*) FILTER (WHERE status = 'Complete') AS total_success,
                COALESCE(AVG(EXTRACT(EPOCH FROM (returned_at - created_at)) / 86400.0), 0) AS avg_ret_all,
                COALESCE((SELECT AVG(ret_days) FROM user_last3), 0) AS avg_ret_3
            FROM user_prior
        ),
        user_cat_stats AS (
            SELECT
                COUNT(*) AS total_orders,
                COUNT(*) FILTER (WHERE up.status = 'Cancelled') AS total_cancel,
                COUNT(*) FILTER (WHERE up.status = 'Returned') AS total_return,
                COUNT(*) FILTER (WHERE up.status = 'Complete') AS total_success
            FROM user_prior up
            CROSS JOIN target t
            WHERE up.product_category = t.product_category
        ),
        order_count AS (
            SELECT COUNT(*) AS num_of_items
            FROM order_items
            WHERE order_id = :order_id
        )
        SELECT
            COALESCE(us.total_return::float / NULLIF(us.total_orders, 0), 0.0) AS "Customer_return_ratio",
            COALESCE(ps.total_return::float / NULLIF(ps.total_orders, 0), 0.0) AS "Product_return_ratio",
            ps.total_orders AS "Product_total_orders",
            ps.total_cancel AS "Product_total_cancel",
            ps.total_return AS "Product_total_return",
            ps.total_success AS "Product_total_success",
            COALESCE((ps.total_cancel + ps.total_return)::float / NULLIF(ps.total_orders, 0), 0.0) AS "Product_loss_ratio",
            COALESCE(ps.total_success::float / NULLIF(ps.total_orders, 0), 0.0) AS "Product_Success_ratio",
            ps.avg_ret_3 AS "Product_Return_days_Avg_3",
            ps.avg_ret_all AS "Product_Return_days_Avg_all",
            us.total_orders AS "User_total_orders",
            us.total_cancel AS "User_total_cancel",
            us.total_return AS "User_total_return",
            us.total_success AS "User_total_success",
            us.avg_ret_3 AS "User_return_days_Avg_3",
            us.avg_ret_all AS "User_return_days_Avg_all",
            COALESCE((us.total_cancel + us.total_return)::float / NULLIF(us.total_orders, 0), 0.0) AS "User_loss_ratio",
            COALESCE(us.total_success::float / NULLIF(us.total_orders, 0), 0.0) AS "User_Success_ratio",
            EXTRACT(MONTH FROM t.created_at)::int AS order_month,
            EXTRACT(DAY FROM t.created_at)::int AS order_day,
            EXTRACT(HOUR FROM t.created_at)::int AS order_hour,
            COALESCE(t.country, 'Unknown') AS country,
            COALESCE(t.gender, 'Unknown') AS gender,
            COALESCE(t.age, 30) AS age,
            COALESCE(t.traffic_source, 'Unknown') AS traffic_source,
            COALESCE(EXTRACT(DAY FROM (t.created_at - t.user_created_at)), 0)::float AS acc_age,
            COALESCE(t.product_category, 'Unknown') AS product_category,
            COALESCE(t.product_brand, 'Unknown') AS product_brand,
            COALESCE(t.dept, 'Unknown') AS "Dept",
            CAST(:sale_price AS float) AS sale_price,
            oc.num_of_items AS num_of_items,
            COALESCE((ucs.total_cancel + ucs.total_return)::float / NULLIF(ucs.total_orders, 0), 0.0) AS "USerCat_loss_ratio",
            COALESCE(ucs.total_success::float / NULLIF(ucs.total_orders, 0), 0.0) AS "UserCat_Success_ratio"
        FROM target t
        CROSS JOIN prod_stats ps
        CROSS JOIN user_stats us
        CROSS JOIN user_cat_stats ucs
        CROSS JOIN order_count oc
    """)

    result = db.execute(
        query,
        {
            "user_id": user_id,
            "product_id": product_id,
            "order_id": order_id,
            "sale_price": float(sale_price),
        },
    )

    row = result.mappings().first()

    if row is None:
        raise ValueError(
            "No matching order found for the given "
            "user_id, product_id and order_id"
        )

    return dict(row)