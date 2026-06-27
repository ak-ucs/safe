# -*- coding: utf-8 -*-
from odoo import models, fields

class AccountPaymentTermLine(models.Model):
    _inherit = 'account.payment.term.line'

    based_on = fields.Selection([
        ('sale_order', 'Sale Order'),
        ('delivery', 'Delivery'),
        ('invoice', 'Invoice - Default')
    ], default='invoice', string="Based On", required=True,
       help="Select the reference date for this payment term line. \n"
            "- Sale Order: Triggers advance payment upon order confirmation.\n"
            "- Delivery: Calculates due date from delivery date.\n"
            "- Invoice - Default: Calculates due date from the standard invoice date.")

    def _get_due_date(self, date_ref):
        if self.based_on == 'delivery':
            delivery_date = self.env.context.get('delivery_date_ucs')
            if delivery_date:
                date_ref = delivery_date
        return super()._get_due_date(date_ref)
