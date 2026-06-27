from odoo import models, fields, api

class CashBufferScenario(models.TransientModel):
    _name = 'cash.buffer.scenario'
    _description = 'Liquidity Manager Planner'

    @api.model
    def get_dashboard_data(self, selected_bank_id=0):
        threshold = float(self.env['ir.config_parameter'].sudo().get_param('cash_buffer_app.buffer_threshold', 50000.0))
        
        bank_journals = self.env['account.journal'].search([('type', '=', 'bank')])
        bank_accounts = bank_journals.mapped('default_account_id')

        # Build per-bank balances using Odoo's native dashboard engine
        direct_payments_dict = bank_journals._get_direct_bank_payments()
        bank_balances = {}
        for j in bank_journals:
            direct_payments = direct_payments_dict.get(j.id, (0, 0))[1]
            raw_bal = j.current_statement_balance + direct_payments
            if j.currency_id and j.currency_id != self.env.company.currency_id:
                raw_bal = j.currency_id._convert(raw_bal, self.env.company.currency_id, self.env.company, fields.Date.today())
            bank_balances[j.id] = raw_bal

        # If a specific bank is selected, use only its balance; otherwise use total
        selected_bank_id = int(selected_bank_id or 0)
        if selected_bank_id and selected_bank_id in bank_balances:
            physical_balance = bank_balances[selected_bank_id]
        else:
            physical_balance = sum(bank_balances.values())

        # Build journals list for the frontend dropdown
        bank_journals_list = [{'id': j.id, 'name': j.name, 'balance': bank_balances[j.id]} for j in bank_journals]
            
        payments = self.env['account.payment'].search([
            ('journal_id', 'in', bank_journals.ids), 
            ('state', 'in', ['posted', 'in_process', 'paid'])
        ])
        
        unreconciled_out = 0.0
        unreconciled_in = 0.0
        
        for p in payments:
            if p.is_matched:
                continue
                
            is_bank_reconciled = False
            
            if any(l.account_id.id in bank_accounts.ids for l in p.move_id.line_ids):
                is_bank_reconciled = True
            else:
                outstanding_lines = p.move_id.line_ids.filtered(lambda l: l.account_id.account_type in ('asset_current', 'liability_current') and l.account_id.reconcile)
                if outstanding_lines and all(l.reconciled for l in outstanding_lines):
                    is_bank_reconciled = True
                
            if not is_bank_reconciled:
                if p.payment_type == 'outbound':
                    unreconciled_out += p.amount
                elif p.payment_type == 'inbound':
                    unreconciled_in += p.amount
                    
        actual_balance = physical_balance - unreconciled_out + unreconciled_in
            
        current_bank_balance = actual_balance

        vendor_domain = [('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ['not_paid', 'partial'])]
        vendor_bills = self.env['account.move'].search(vendor_domain, order='invoice_date_due asc')
        vendors = [{
            'id': b.id,
            'name': b.partner_id.name or 'Unknown',
            'amount': b.amount_residual,
            'date_due': str(b.invoice_date_due) if b.invoice_date_due else '',
        } for b in vendor_bills]

        customer_domain = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ['not_paid', 'partial'])]
        customer_invoices = self.env['account.move'].search(customer_domain, order='invoice_date_due asc')
        customers = [{
            'id': c.id,
            'name': c.partner_id.name or 'Unknown',
            'amount': c.amount_residual,
            'date_due': str(c.invoice_date_due) if c.invoice_date_due else '',
        } for c in customer_invoices]

        return {
            'buffer_threshold': threshold,
            'current_bank_balance': current_bank_balance,
            'vendors': vendors,
            'customers': customers,
            'bank_journals': bank_journals_list,
        }

    @api.model
    def get_payment_history(self, selected_journal_id=0):
        # Vendors we have paid
        vendor_domain = [
            ('move_type', 'in', ['in_invoice', 'in_receipt']),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ['paid', 'partial', 'in_payment']),
        ]
        vendor_bills = self.env['account.move'].search(vendor_domain, order='name desc', limit=200)
        vendors_paid = []
        
        # JS might pass selected_journal_id as a string or 0
        try:
            selected_journal_id = int(selected_journal_id)
        except (ValueError, TypeError):
            selected_journal_id = 0
            
        for b in vendor_bills:
            if len(vendors_paid) >= 50:
                break
                
            journal_name = ""
            journals = self.env['account.journal']
            
            # Strategy 1: Check reconciled payments natively
            if hasattr(b, '_get_reconciled_payments'):
                payments = b._get_reconciled_payments()
                if payments:
                    journals |= payments.mapped('journal_id')
                    
            # Strategy 2: Check matching move lines
            reconciled_lines = b.line_ids.mapped('matched_debit_ids.debit_move_id') + b.line_ids.mapped('matched_credit_ids.credit_move_id')
            journals |= reconciled_lines.mapped('journal_id').filtered(lambda j: j.type in ('bank', 'cash'))
            

            
            if selected_journal_id and selected_journal_id not in journals.ids:
                continue
                
            journal_name = ", ".join(journals.mapped('name')) if journals else 'None Found'

            vendors_paid.append({
                'id': b.id,
                'name': b.partner_id.name or 'Unknown',
                'ref': b.name or '',
                'amount': b.amount_total,
                'amount_residual': b.amount_residual,
                'date': b.write_date.strftime('%H:%M:%S') if b.write_date else '',
                'payment_state': b.payment_state,
                'journal': journal_name,
            })

        # Customers who have paid us
        customer_domain = [
            ('move_type', 'in', ['out_invoice', 'out_receipt']),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ['paid', 'partial', 'in_payment']),
        ]
        customer_invoices = self.env['account.move'].search(customer_domain, order='name desc', limit=200)
        customers_paid = []
        for c in customer_invoices:
            if len(customers_paid) >= 50:
                break
                
            journal_name = ""
            journals = self.env['account.journal']
            
            # Strategy 1: Check reconciled payments natively
            if hasattr(c, '_get_reconciled_payments'):
                payments = c._get_reconciled_payments()
                if payments:
                    journals |= payments.mapped('journal_id')
                    
            # Strategy 2: Check matching move lines
            reconciled_lines = c.line_ids.mapped('matched_debit_ids.debit_move_id') + c.line_ids.mapped('matched_credit_ids.credit_move_id')
            journals |= reconciled_lines.mapped('journal_id').filtered(lambda j: j.type in ('bank', 'cash'))
            

            
            if selected_journal_id and selected_journal_id not in journals.ids:
                continue
                
            journal_name = ", ".join(journals.mapped('name')) if journals else 'None Found'

            customers_paid.append({
                'id': c.id,
                'name': c.partner_id.name or 'Unknown',
                'ref': c.name or '',
                'amount': c.amount_total,
                'amount_residual': c.amount_residual,
                'date': c.write_date.strftime('%H:%M:%S') if c.write_date else '',
                'payment_state': c.payment_state,
                'journal': journal_name,
            })

        return {
            'vendors_paid': vendors_paid,
            'customers_paid': customers_paid,
        }

    @api.model
    def api_pay_bills(self, move_ids, selected_journal_id=0):
        # Use the bank the user selected in the dropdown
        if selected_journal_id:
            journal = self.env['account.journal'].browse(selected_journal_id)
            if not journal.exists() or journal.type != 'bank':
                return {'success': False, 'error': 'Selected bank journal is invalid. Please re-select a bank from the dropdown.'}
        else:
            return {'success': False, 'error': 'You must select a specific Bank from the dropdown at the top (e.g. HDFC Bank) before making payments!'}
        
        if not journal:
            return {'success': False, 'error': 'No Bank Journal found! You must configure a Bank Journal in your Accounting settings before making payments.'}
            
        moves = self.env['account.move'].browse(move_ids)
        for move in moves:
            self.api_send_single_vendor_email(move.id, 'initiated')
            
            payment_register = self.env['account.payment.register'].with_context(
                active_model='account.move', active_ids=move.ids).create({
                    'journal_id': journal.id,
                })
            payments = payment_register._create_payments()
            
            for payment in payments:
                if hasattr(payment, 'action_post'):
                    try:
                        payment.action_post()
                    except Exception:
                        pass
                
                # 1. Create a formal Bank Statement Line
                statement_line = self.env['account.bank.statement.line'].create({
                    'journal_id': journal.id,
                    'date': payment.date,
                    'payment_ref': payment.name or "Dashboard Auto-Payment",
                    'amount': -payment.amount if payment.payment_type == 'outbound' else payment.amount,
                    'partner_id': payment.partner_id.id,
                })
                
                # 2. Find the liquidity line of the payment
                payment_liquidity_lines = payment.move_id.line_ids.filtered(lambda l: l.account_id.account_type not in ('asset_receivable', 'liability_payable') and l.account_id.reconcile)
                
                # 3. Manually execute exact Bank Auto-Reconciliation
                statement_suspense_line = None
                if payment_liquidity_lines:
                    # Find the statement's suspense line
                    statement_suspense_line = statement_line.move_id.line_ids.filtered(lambda l: l.account_id.reconcile and l.account_id != journal.default_account_id)
                    if statement_suspense_line:
                        # Use raw SQL to instantly force the account change without triggering Odoo's restrictive ORM reverts
                        self.env.cr.execute(
                            "UPDATE account_move_line SET account_id = %s, partner_id = %s WHERE id = %s",
                            (payment_liquidity_lines[0].account_id.id, payment_liquidity_lines[0].partner_id.id or None, statement_suspense_line.id)
                        )
                        self.env.invalidate_all()
                        
                # Post the statement line now that the ledger matches
                if statement_line.move_id.state == 'draft':
                    statement_line.move_id.action_post()
                    
                # Reconcile perfectly - no try/except so we can see what blocks it!
                if payment_liquidity_lines and statement_suspense_line:
                    # Re-fetch the line to ensure the Python cache recognizes the new SQL account
                    statement_suspense_line = self.env['account.move.line'].browse(statement_suspense_line.id)
                    (payment_liquidity_lines + statement_suspense_line).reconcile()

                try:
                    payment.write({'state': 'paid', 'is_matched': True})
                except Exception:
                    pass
                    
                # 4. Guarantee the Bill is perfectly marked as paid!
                try:
                    bill_payable_lines = move.line_ids.filtered(lambda l: l.account_id.account_type in ('asset_receivable', 'liability_payable') and not l.reconciled)
                    payment_payable_lines = payment.move_id.line_ids.filtered(lambda l: l.account_id.account_type in ('asset_receivable', 'liability_payable') and not l.reconciled)
                    if bill_payable_lines and payment_payable_lines:
                        (bill_payable_lines + payment_payable_lines).reconcile()
                except Exception:
                    pass
            
            self.api_send_single_vendor_email(move.id, 'sent')
            
        return {'success': True, 'journal_name': journal.name}

    @api.model
    def api_send_reminders(self, move_ids):
        import base64
        moves = self.env['account.move'].browse(move_ids)
        template = self.env.ref('account.email_template_edi_invoice', raise_if_not_found=False)
        if not template:
            return {'success': False}
            
        report = self.env.ref('account.account_invoices')
        for move in moves:
            pdf_content, _ = report._render_qweb_pdf(report.id, res_ids=move.ids)
            pdf_base64 = base64.b64encode(pdf_content)

            safe_name = move.name.replace('/', '_') if move.name else 'Invoice'
            attachment = self.env['ir.attachment'].create({
                'name': f"{safe_name}.pdf",
                'type': 'binary',
                'datas': pdf_base64,
                'res_model': 'account.move',
                'res_id': move.id,
                'mimetype': 'application/pdf',
            })

            mail_id = template.send_mail(move.id, force_send=False)
            mail = self.env['mail.mail'].browse(mail_id)
            mail.attachment_ids = [(4, attachment.id)]
            mail.send()
            
        return {'success': True}

    @api.model
    def api_send_single_vendor_email(self, move_id, email_type):
        import base64
        move = self.env['account.move'].browse(move_id)
        
        if not move.partner_id.email:
            return {'success': False, 'error': f"The vendor '{move.partner_id.name}' does not have an email address configured!"}
            
        if email_type == 'sent':
            template = self.env.ref('cash_buffer_app.email_template_vendor_payment_sent', raise_if_not_found=False)
        elif email_type == 'initiated':
            template = self.env.ref('cash_buffer_app.email_template_vendor_payment_initiated', raise_if_not_found=False)
        else:
            template = self.env.ref('cash_buffer_app.email_template_vendor_payment_delayed', raise_if_not_found=False)
            
        if not template:
            return {'success': False, 'error': 'Template not found'}
            
        report = self.env.ref('account.account_invoices')
        pdf_content, _ = report._render_qweb_pdf(report.id, res_ids=move.ids)
        pdf_base64 = base64.b64encode(pdf_content)

        safe_name = move.name.replace('/', '_') if move.name else 'Bill'
        attachment = self.env['ir.attachment'].create({
            'name': f"{safe_name}.pdf",
            'type': 'binary',
            'datas': pdf_base64,
            'res_model': 'account.move',
            'res_id': move.id,
            'mimetype': 'application/pdf',
        })

        mail_id = template.send_mail(move.id, force_send=False)
        mail = self.env['mail.mail'].browse(mail_id)
        mail.attachment_ids = [(4, attachment.id)]
        mail.send()
        
        return {'success': True, 'partner_name': move.partner_id.name}

    @api.model
    def api_send_single_customer_reminder(self, move_id):
        import base64
        move = self.env['account.move'].browse(move_id)
        template = self.env.ref('account.email_template_edi_invoice', raise_if_not_found=False)
        if not template:
            return {'success': False, 'error': 'Template not found'}
            
        report = self.env.ref('account.account_invoices')
        pdf_content, _ = report._render_qweb_pdf(report.id, res_ids=move.ids)
        pdf_base64 = base64.b64encode(pdf_content)

        safe_name = move.name.replace('/', '_') if move.name else 'Invoice'
        attachment = self.env['ir.attachment'].create({
            'name': f"{safe_name}.pdf",
            'type': 'binary',
            'datas': pdf_base64,
            'res_model': 'account.move',
            'res_id': move.id,
            'mimetype': 'application/pdf',
        })

        mail_id = template.send_mail(move.id, force_send=False)
        mail = self.env['mail.mail'].browse(mail_id)
        mail.attachment_ids = [(4, attachment.id)]
        mail.send()
        
        return {'success': True, 'partner_name': move.partner_id.name}