import logging

from odoo.upgrade import util

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    _convert_standard_price_usd_to_company_dependent(cr)


def _convert_standard_price_usd_to_company_dependent(cr):
    """Convert `standard_price_usd` to company-dependent, with the value it had for every company."""
    if util.column_type(cr, "product_template", "standard_price_usd") == "jsonb":
        _logger.info("standard_price_usd is already company dependent, nothing to convert")
        return
    util.make_field_company_dependent(
        cr,
        model="product.template",
        field="standard_price_usd",
        type="float",
        company_field=None,
    )
    cr.execute("SELECT FROM product_template WHERE standard_price_usd IS NOT NULL;")
    _logger.info("standard_price_usd converted to company dependent on %d products", cr.rowcount)
