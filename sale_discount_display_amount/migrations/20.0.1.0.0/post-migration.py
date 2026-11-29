# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import SUPERUSER_ID, api

from odoo.addons.sale_discount_display_amount.hooks import (
    recompute_discount_display_fields,
)


def migrate(cr, version):
    # The amounts of 19.0 were computed line by line by this module. They now
    # follow `sale.order._get_advantages()` and the base lines of core, which
    # differ for global discount and loyalty lines, surcharges and rounding.
    env = api.Environment(cr, SUPERUSER_ID, {})
    recompute_discount_display_fields(env)
