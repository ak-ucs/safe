# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.exceptions import UserError

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_confirm(self):
        res = super(SaleOrder, self).action_confirm()
        for order in self:
            if order.payment_term_id:
                # Check if any payment term line is based on 'sale_order'
                advance_lines = order.payment_term_id.line_ids.filtered(lambda l: l.based_on == 'sale_order')
                if advance_lines:
                    total_advance_percentage = sum(line.value_amount for line in advance_lines if line.value == 'percent')
                    if total_advance_percentage > 0:
                        # Automatically trigger down payment invoice
                        context = {
                            'active_model': 'sale.order',
                            'active_ids': order.ids,
                            'active_id': order.id,
                        }
                        wizard = self.env['sale.advance.payment.inv'].with_context(context).create({
                            'advance_payment_method': 'percentage',
                            'amount': total_advance_percentage,
                        })
                        # Generate the invoice
                        wizard.create_invoices()
        return res
