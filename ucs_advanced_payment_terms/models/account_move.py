# -*- coding: utf-8 -*-
from odoo import models, api, fields
from odoo.tools.misc import frozendict

class AccountMove(models.Model):
    _inherit = 'account.move'

    @api.depends('delivery_date', 'invoice_payment_term_id', 'invoice_date', 'currency_id', 'amount_total_in_currency_signed', 'invoice_date_due')
    def _compute_needed_terms(self):
        for move in self:
            if move.delivery_date:
                super(AccountMove, move.with_context(delivery_date_ucs=move.delivery_date))._compute_needed_terms()
            else:
                super(AccountMove, move)._compute_needed_terms()
            
            # Post-process for final invoices with down payments to properly distribute delivery installments
            if move.is_invoice(True) and move.invoice_payment_term_id:
                pt = move.invoice_payment_term_id
                so_lines = pt.line_ids.filtered(lambda l: l.based_on == 'sale_order')
                del_lines = pt.line_ids.filtered(lambda l: l.based_on == 'delivery')
                
                # Down payment deductions are standard lines with negative amounts
                dp_lines = move.invoice_line_ids.filtered(lambda l: l.display_type == 'product' and l.price_subtotal < 0)
                if so_lines and del_lines and dp_lines:
                    total_del_percent = sum(l.value_amount for l in del_lines if l.value == 'percent')
                    if total_del_percent > 0:
                        # Clear standard terms and rebuild them based strictly on delivery proportions
                        move.needed_terms = {}
                        
                        amount_total = move.amount_total_signed
                        amount_total_curr = move.amount_total_in_currency_signed
                        
                        residual = amount_total
                        residual_curr = amount_total_curr
                        
                        date_ref = move.delivery_date or move.invoice_date or fields.Date.context_today(move)
                        
                        for i, line in enumerate(del_lines):
                            date_maturity = line.with_context(delivery_date_ucs=move.delivery_date)._get_due_date(date_ref)
                            
                            is_last = (i == len(del_lines) - 1)
                            if is_last:
                                amt = residual
                                amt_curr = residual_curr
                            else:
                                proportion = (line.value_amount / total_del_percent) if line.value == 'percent' else 0
                                amt = move.company_currency_id.round(amount_total * proportion) if move.company_currency_id else (amount_total * proportion)
                                amt_curr = move.currency_id.round(amount_total_curr * proportion) if move.currency_id else (amount_total_curr * proportion)
                                
                            residual -= amt
                            residual_curr -= amt_curr
                            
                            key = frozendict({
                                'move_id': move.id,
                                'date_maturity': fields.Date.to_date(date_maturity),
                                'discount_date': False,
                            })
                            values = {
                                'balance': amt,
                                'amount_currency': amt_curr,
                                'discount_date': False,
                                'discount_balance': 0.0,
                                'discount_amount_currency': 0.0,
                            }
                            if key not in move.needed_terms:
                                move.needed_terms[key] = values
                            else:
                                move.needed_terms[key]['balance'] += values['balance']
                                move.needed_terms[key]['amount_currency'] += values['amount_currency']
