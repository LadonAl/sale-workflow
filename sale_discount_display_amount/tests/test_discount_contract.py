# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import importlib.util
from pathlib import Path

from odoo import Command
from odoo.tests.common import TransactionCase

from odoo.addons.sale_discount_display_amount import hooks


class TestDiscountContract(TransactionCase):
    """The amounts of the module follow core's `sale.order._get_advantages()`."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        tax_group = cls.env["account.tax.group"].create(
            {"name": "Tax group TEST", "country_id": cls.env.ref("base.us").id}
        )
        cls.tax = cls.env["account.tax"].create(
            {
                "name": "Tax 15% TEST",
                "tax_group_id": tax_group.id,
                "type_tax_use": "sale",
                "amount_type": "percent",
                "amount": 15,
            }
        )
        cls.product = cls.env["product.product"].create(
            {"name": "Product TEST", "type": "consu"}
        )
        cls.customer = cls.env["res.partner"].create({"name": "Customer TEST"})

    def _order(self, lines, **vals):
        """lines: (price_unit, qty, discount) triplets, all with the 15% tax."""
        return self.env["sale.order"].create(
            {
                "partner_id": self.customer.id,
                **vals,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "price_unit": price_unit,
                            "product_uom_qty": qty,
                            "discount": discount,
                            "tax_ids": [Command.set(self.tax.ids)],
                        }
                    )
                    for price_unit, qty, discount in lines
                ],
            }
        )

    def _assert_order_follows_core(self, order):
        advantage_excl, advantage_incl = order._get_advantages()
        self.assertAlmostEqual(order.discount_subtotal, -advantage_excl)
        self.assertAlmostEqual(order.discount_total, -advantage_incl)
        self.assertAlmostEqual(
            order.price_subtotal_no_discount, order.amount_untaxed - advantage_excl
        )
        self.assertAlmostEqual(
            order.price_total_no_discount, order.amount_total - advantage_incl
        )

    def test_order_fields_follow_get_advantages(self):
        order = self._order([(30.75, 1, 10), (19.99, 3, 25), (8.5, 2, 0)])
        self.assertTrue(order._get_advantages()[1])
        self._assert_order_follows_core(order)

    def test_lines_sum_to_order_for_plain_order(self):
        order = self._order([(30.75, 1, 10), (20.0, 3, 25), (8.5, 2, 0)])
        for field in (
            "price_subtotal_no_discount",
            "price_total_no_discount",
            "discount_subtotal",
            "discount_total",
        ):
            self.assertAlmostEqual(
                sum(order.order_line.mapped(field)), order[field], msg=field
            )
        self._assert_order_follows_core(order)

    def test_line_amounts_tax_excluded_document(self):
        order = self._order([(100.0, 2, 10)], document_tax_mode="tax_excluded")
        line = order.order_line
        self.assertAlmostEqual(line.price_subtotal, 180.0)
        self.assertAlmostEqual(line.price_subtotal_no_discount, 200.0)
        self.assertAlmostEqual(line.price_total_no_discount, 230.0)
        self.assertAlmostEqual(line.discount_subtotal, 20.0)
        self.assertAlmostEqual(line.discount_total, 23.0)
        self._assert_order_follows_core(order)

    def test_line_amounts_tax_included_document(self):
        order = self._order([(100.0, 2, 10)], document_tax_mode="tax_included")
        line = order.order_line
        # The price of 100.0 contains the tax: 200.0 / 1.15 = 173.91
        self.assertAlmostEqual(line.price_total, 180.0)
        self.assertAlmostEqual(line.price_total_no_discount, 200.0)
        self.assertAlmostEqual(line.price_subtotal_no_discount, 173.91)
        self.assertAlmostEqual(line.discount_total, 20.0)
        self.assertAlmostEqual(line.discount_subtotal, 17.39)
        self._assert_order_follows_core(order)

    def test_document_tax_mode_change_recomputes(self):
        order = self._order([(100.0, 1, 10)], document_tax_mode="tax_excluded")
        self.assertAlmostEqual(order.order_line.price_total_no_discount, 115.0)
        order.document_tax_mode = "tax_included"
        self.assertAlmostEqual(order.order_line.price_total_no_discount, 100.0)
        self._assert_order_follows_core(order)

    def test_discount_zero_and_hundred(self):
        order = self._order([(50.0, 1, 0)])
        line = order.order_line
        self.assertEqual(line.discount_total, 0)
        self.assertEqual(line.discount_subtotal, 0)
        self.assertEqual(line.price_subtotal_no_discount, line.price_subtotal)
        self.assertEqual(line.price_total_no_discount, line.price_total)
        self.assertEqual(order.discount_total, 0)
        self.assertEqual(order.price_total_no_discount, order.amount_total)
        line.discount = 100
        self.assertEqual(line.price_total, 0)
        self.assertAlmostEqual(line.price_subtotal_no_discount, 50.0)
        self.assertAlmostEqual(line.price_total_no_discount, 57.5)
        self.assertAlmostEqual(line.discount_subtotal, 50.0)
        self.assertAlmostEqual(line.discount_total, 57.5)
        self.assertAlmostEqual(order.discount_total, 57.5)
        self.assertAlmostEqual(order.price_total_no_discount, 57.5)
        self._assert_order_follows_core(order)

    def test_surcharge_is_not_a_discount(self):
        # Same as core: a negative discount belongs to the undiscounted price
        order = self._order([(100.0, 1, -10)])
        line = order.order_line
        self.assertAlmostEqual(line.price_subtotal, 110.0)
        self.assertEqual(line.discount_total, 0)
        self.assertAlmostEqual(line.price_total_no_discount, line.price_total)
        self.assertEqual(order.discount_total, 0)
        self._assert_order_follows_core(order)

    def test_global_discount_line_counts_at_order_level_only(self):
        # Core counts global discount lines in the advantage of the order; the
        # line itself has no discount.
        order = self._order([(100.0, 1, 0)])
        discount_line = self.env["sale.order.line"].create(
            {
                "order_id": order.id,
                "product_id": self.product.id,
                "price_unit": -20.0,
                "tax_ids": [Command.set(self.tax.ids)],
                "extra_tax_data": {"computation_key": "global_discount,test"},
            }
        )
        self.assertEqual(discount_line.discount_total, 0)
        self.assertAlmostEqual(order.discount_subtotal, 20.0)
        self.assertAlmostEqual(order.discount_total, 23.0)
        self.assertAlmostEqual(order.price_subtotal_no_discount, 100.0)
        self._assert_order_follows_core(order)

    def test_recompute_hook_restores_stored_values(self):
        order = self._order([(30.75, 1, 10), (20.0, 2, 0)])
        expected = {name: order[name] for name in hooks.ORDER_FIELDS} | {
            "line": order.order_line.mapped("discount_total")
        }
        self.env.cr.execute(
            "UPDATE sale_order SET discount_total = 999, discount_subtotal = 999,"
            " price_total_no_discount = 999, price_subtotal_no_discount = 999"
            " WHERE id = %s",
            [order.id],
        )
        self.env.cr.execute(
            "UPDATE sale_order_line SET discount_total = 999,"
            " price_total_no_discount = 999 WHERE order_id = %s",
            [order.id],
        )
        self.env.invalidate_all()
        hooks.recompute_discount_display_fields(self.env)
        for name in hooks.ORDER_FIELDS:
            self.assertAlmostEqual(order[name], expected[name], msg=name)
        self.assertEqual(order.order_line.mapped("discount_total"), expected["line"])

    def test_post_migration_script(self):
        path = Path(hooks.__file__).parent / "migrations/20.0.1.0.0/post-migration.py"
        spec = importlib.util.spec_from_file_location("post_migration", path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        order = self._order([(30.75, 1, 10)])
        good = order.discount_total
        self.env.cr.execute(
            "UPDATE sale_order SET discount_total = 999 WHERE id = %s", [order.id]
        )
        self.env.invalidate_all()
        script.migrate(self.env.cr, "19.0.1.0.0")
        self.assertAlmostEqual(order.discount_total, good)

    def test_report_shows_discount_rows(self):
        self.env.user.group_ids |= self.env.ref("sale.group_discount_per_so_line")
        self.env.company.report_total_without_discount = True
        order = self._order([(100.0, 1, 10)])
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", order.ids
        )
        text = html.decode()
        self.assertIn("Total Without Discount", text)
        self.assertIn("115.00", text)
        self.assertIn("11.50", text)

    def test_early_payment_discount_is_not_a_discount(self):
        # In "mixed" mode core lowers the tax of the order for the early
        # payment: this is not a discount of the lines, the order amounts stay
        # the amounts of the order.
        term = self.env["account.payment.term"].create(
            {
                "name": "2% 10 days TEST",
                "early_discount": True,
                "discount_percentage": 2,
                "discount_days": 10,
                "early_pay_discount_computation": "mixed",
            }
        )
        order = self._order([(100.0, 1, 0)], payment_term_id=term.id)
        self.assertEqual(order.discount_total, 0)
        self.assertEqual(order.discount_subtotal, 0)
        self.assertAlmostEqual(order.price_total_no_discount, order.amount_total)
        self.assertAlmostEqual(order.price_subtotal_no_discount, order.amount_untaxed)
        self.assertNotAlmostEqual(
            order.price_total_no_discount, order.order_line.price_total_no_discount
        )
