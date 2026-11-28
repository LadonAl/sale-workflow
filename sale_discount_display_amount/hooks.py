# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import logging

from odoo.fields import Domain
from odoo.tools import split_every
from odoo.tools.sql import column_exists, create_column

_logger = logging.getLogger(__name__)

COLUMNS = (
    ("sale_order", "price_subtotal_no_discount"),
    ("sale_order", "price_total_no_discount"),
    ("sale_order", "discount_total"),
    ("sale_order_line", "price_subtotal_no_discount"),
    ("sale_order_line", "price_total_no_discount"),
    ("sale_order_line", "discount_total"),
    ("sale_order_line", "discount_subtotal"),
)


ORDER_FIELDS = (
    "price_subtotal_no_discount",
    "price_total_no_discount",
    "discount_total",
    "discount_subtotal",
)


def recompute_discount_display_fields(env):
    """Recompute the stored amounts of the orders that can have a discount.

    A line with a discount, or with a negative price (global discount and
    loyalty lines), is what makes the amounts differ from the plain totals.
    """
    Order = env["sale.order"]
    orders = Order.search(
        [
            (
                "order_line",
                "any",
                Domain("discount", "!=", 0) | Domain("price_unit", "<", 0),
            )
        ]
    )
    for order_ids in split_every(500, orders.ids):
        batch = Order.browse(order_ids)
        batch.order_line._update_discount_display_fields()
        for name in ORDER_FIELDS:
            env.add_to_compute(Order._fields[name], batch)
        env.flush_all()
        env.invalidate_all()


def pre_init_hook(env):
    cr = env.cr  # Retrieve the database cursor
    for table, column in COLUMNS:
        if not column_exists(cr, table, column):
            _logger.info("Create discount column %s in database", column)
            create_column(cr, table, column, "numeric")


def post_init_hook(env):
    cr = env.cr  # Retrieve the database cursor
    _logger.info("Compute discount columns")

    query = """
    update sale_order_line
    set
        price_subtotal_no_discount = price_subtotal,
        price_total_no_discount = price_total
    where discount = 0.0
    """
    cr.execute(query)

    query = """
    update sale_order
    set
        price_subtotal_no_discount = amount_untaxed,
        price_total_no_discount = amount_total
    """
    cr.execute(query)

    recompute_discount_display_fields(env)
