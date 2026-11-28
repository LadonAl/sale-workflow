# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.tests.common import TransactionCase


class TestDiscountDisplay(TransactionCase):
    def test_sale_discount_value(self):
        product1 = self.env["product.product"].create(
            {"name": "Product TEST", "type": "consu"}
        )
        customer = self.env["res.partner"].create(
            {"name": "Customer TEST", "is_company": False, "email": "test@tes.ttest"}
        )
        # The 15% sale tax used to come from the demo data, which is not installed
        tax_group = self.env["account.tax.group"].create(
            {"name": "Tax group TEST", "country_id": self.env.ref("base.us").id}
        )
        tax = self.env["account.tax"].create(
            {
                "name": "Tax 15%",
                "tax_group_id": tax_group.id,
                "type_tax_use": "sale",
                "amount_type": "percent",
                "amount": 15,
            }
        )
        so = self.env["sale.order"].create({"partner_id": customer.id})
        self.env["sale.order.line"].create(
            {
                "order_id": so.id,
                "product_id": product1.id,
                "price_unit": 30.75,
                "tax_ids": [Command.set(tax.ids)],
            }
        )

        first_line = so.order_line[0]
        first_line.discount = 10
        self.assertAlmostEqual(first_line.price_subtotal_no_discount, 30.75)
        self.assertAlmostEqual(first_line.price_total_no_discount, 35.36)
        self.assertAlmostEqual(first_line.discount_total, 3.53)
        self.assertAlmostEqual(so.price_subtotal_no_discount, 30.75)
        self.assertAlmostEqual(so.price_total_no_discount, 35.36)
        self.assertAlmostEqual(so.discount_total, 3.53)
        self.assertAlmostEqual(so.discount_subtotal, 3.07)

    def test_sale_without_discount_value(self):
        product2 = self.env["product.product"].create(
            {"name": "Product TEST", "type": "consu"}
        )
        customer2 = self.env["res.partner"].create(
            {"name": "Customer TEST", "is_company": False, "email": "test@tes.ttest"}
        )
        so2 = self.env["sale.order"].create({"partner_id": customer2.id})
        self.env["sale.order.line"].create(
            {"order_id": so2.id, "product_id": product2.id, "price_unit": 30.75}
        )
        first_line = so2.order_line[0]
        self.assertEqual(first_line.price_total_no_discount, first_line.price_total)
