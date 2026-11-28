# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    display_discount_with_tax = fields.Boolean(
        name="Show the Discount with TAX",
        help="Check this field to show the Discount with TAX",
        related="company_id.display_discount_with_tax",
    )
    discount_total = fields.Monetary(
        compute="_compute_discount_total",
        name="Discount total",
        currency_field="currency_id",
        store=True,
    )
    discount_subtotal = fields.Monetary(
        compute="_compute_discount_total",
        name="Discount Subtotal",
        currency_field="currency_id",
        store=True,
    )
    price_subtotal_no_discount = fields.Monetary(
        compute="_compute_discount_total",
        name="Subtotal Without Discount",
        currency_field="currency_id",
        store=True,
    )
    price_total_no_discount = fields.Monetary(
        compute="_compute_discount_total",
        name="Total Without Discount",
        currency_field="currency_id",
        store=True,
    )

    @api.model
    def _get_compute_discount_total_depends(self):
        # What `_get_advantages()` reads besides the amounts of the order.
        return [
            "amount_untaxed",
            "amount_total",
            "currency_id",
            "document_tax_mode",
            "partner_id",
            "order_line.discount",
            "order_line.display_type",
            "order_line.extra_tax_data",
            "order_line.price_unit",
            "order_line.product_uom_qty",
            "order_line.tax_ids",
        ]

    @api.depends(lambda self: self._get_compute_discount_total_depends())
    def _compute_discount_total(self):
        for order in self:
            # Core gives the advantage (what the discounts take off) as a
            # negative amount, the amounts of this module are positive.
            advantage_excl, advantage_incl = order._get_advantages()
            order.update(
                {
                    "discount_subtotal": -advantage_excl,
                    "discount_total": -advantage_incl,
                    "price_subtotal_no_discount": order.amount_untaxed - advantage_excl,
                    "price_total_no_discount": order.amount_total - advantage_incl,
                }
            )
