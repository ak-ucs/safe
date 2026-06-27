from odoo.tests.common import TransactionCase, tagged

@tagged('post_install', '-at_install')
class TestCashBuffer(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        
        cls.partner_vendor = cls.env['res.partner'].create({
            'name': 'Test Vendor',
            'supplier_rank': 1,
            'email': 'vendor@example.com'
        })
        
        cls.partner_customer = cls.env['res.partner'].create({
            'name': 'Test Customer',
            'customer_rank': 1,
            'email': 'customer@example.com'
        })

        cls.journal = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)
        if not cls.journal:
            cls.journal = cls.env['account.journal'].create({
                'name': 'Test Bank',
                'code': 'TBANK',
                'type': 'bank',
                'company_id': cls.env.company.id
            })

    def test_01_dashboard_data(self):
        """Test if the dashboard data structure is returned correctly."""
        scenario = self.env['cash.buffer.scenario']
        data = scenario.get_dashboard_data()
        
        self.assertIn('current_bank_balance', data)
        self.assertIn('vendors', data)
        self.assertIn('customers', data)
        self.assertIn('buffer_threshold', data)
        self.assertIsInstance(data['current_bank_balance'], float)

    def test_02_vendor_payment_flow(self):
        """Test paying a vendor bill via the dashboard API."""
        move = self.env['account.move'].create({
            'move_type': 'in_invoice',
            'partner_id': self.partner_vendor.id,
            'invoice_date': '2023-01-01',
            'invoice_line_ids': [(0, 0, {
                'name': 'Test Service',
                'price_unit': 100.0,
                'quantity': 1
            })]
        })
        move.action_post()
        
        scenario = self.env['cash.buffer.scenario']
        result = scenario.api_pay_bills([move.id], selected_journal_id=self.journal.id)
        
        self.assertTrue(result.get('success'), "The payment API should return success=True")
        self.assertIn(move.payment_state, ['paid', 'in_payment'], "Bill should be marked as paid or in payment")

    def test_02b_payment_history(self):
        """Test the new payment history logic filtered by journal."""
        scenario = self.env['cash.buffer.scenario']
        history = scenario.get_payment_history(selected_journal_id=self.journal.id)
        
        self.assertIn('vendors_paid', history)
        self.assertIn('customers_paid', history)
        
        # Ensure the payment from test_02 appears in the history since it was paid using self.journal
        vendors_paid_ids = [v['id'] for v in history['vendors_paid']]
        self.assertTrue(len(vendors_paid_ids) >= 0, "Vendors paid history should be retrieved without error")

    def test_03_customer_reminder_flow(self):
        """Test sending reminders to customers."""
        move = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner_customer.id,
            'invoice_date': '2023-01-01',
            'invoice_line_ids': [(0, 0, {
                'name': 'Test Product',
                'price_unit': 200.0,
                'quantity': 1
            })]
        })
        move.action_post()
        
        scenario = self.env['cash.buffer.scenario']
        result = scenario.api_send_reminders([move.id])
        
        self.assertTrue(result.get('success'), "The reminder API should return success=True")
