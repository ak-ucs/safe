# -*- coding: utf-8 -*-
from odoo import models, _
from odoo.exceptions import UserError

class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def button_validate(self):
        for picking in self:
            if picking.picking_type_code == 'outgoing' and picking.sale_id:
                order = picking.sale_id
                if order.payment_term_id:
                    advance_lines = order.payment_term_id.line_ids.filtered(lambda l: l.based_on == 'sale_order')
                    if advance_lines:
                        total_advance_percentage = sum(line.value_amount for line in advance_lines if line.value == 'percent')
                        if total_advance_percentage > 0:
                            posted_invoices = order.invoice_ids.filtered(lambda inv: inv.state == 'posted')
                            
                            paid_amount = sum(
                                inv.amount_total for inv in posted_invoices if inv.payment_state in ('paid', 'in_payment')
                            )
                            for inv in posted_invoices:
                                if inv.payment_state == 'partial':
                                    paid_amount += (inv.amount_total - inv.amount_residual)

                            required_advance_amount = (order.amount_total * total_advance_percentage) / 100.0

                            if paid_amount < (required_advance_amount - 0.05):
                                raise UserError(_(
                                    "Delivery cannot be validated until the mandatory advance payment of %(percentage)s%% (%(amount)s) is received and processed.\n"
                                    "Currently paid: %(paid)s",
                                    percentage=total_advance_percentage,
                                    amount=required_advance_amount,
                                    paid=paid_amount
                                ))

        return super(StockPicking, self).button_validate()

    def _action_done(self):
        res = super(StockPicking, self)._action_done()
        for picking in self:
            if picking.picking_type_code == 'outgoing' and picking.sale_id:
                # Automatically generate invoice for delivered quantities and deduct down payments
                invoices = picking.sale_id._create_invoices(final=True)
                for inv in invoices:
                    if picking.date_done:
                        inv.delivery_date = picking.date_done.date()
                        inv._compute_needed_terms()
        return res
