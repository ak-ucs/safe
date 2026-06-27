# -*- coding: utf-8 -*-
from odoo import models

class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = 'sale.advance.payment.inv'

    def _prepare_down_payment_invoice_values(self, order, so_lines):
        res = super()._prepare_down_payment_invoice_values(order, so_lines)
        # We must remove the 30/70 payment term from this specific invoice
        res['invoice_payment_term_id'] = False
        return res
