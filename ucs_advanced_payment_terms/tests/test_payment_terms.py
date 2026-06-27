# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError
from datetime import timedelta
from odoo import fields

class TestAdvancedPaymentTerms(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env
        cls.product = cls.env['product.product'].create({
            'name': 'Test Product',
            'type': 'consu',
            'list_price': 100.0,
            'is_storable': True,
            'taxes_id': False,
        })
        cls.partner = cls.env['res.partner'].create({'name': 'Test Customer'})
        
        # Create the custom payment term
        cls.payment_term = cls.env['account.payment.term'].create({
            'name': '30% Advance, 70% Delivery',
            'line_ids': [
                (0, 0, {
                    'value': 'percent',
                    'value_amount': 30.0,
                    'based_on': 'sale_order',
                    'delay_type': 'days_after',
                    'nb_days': 0,
                }),
                (0, 0, {
                    'value': 'percent',
                    'value_amount': 70.0,
                    'based_on': 'delivery',
                    'delay_type': 'days_after',
                    'nb_days': 10,
                })
            ]
        })

    def test_01_advance_invoice_on_confirm(self):
        """Test that confirming SO automatically generates advance invoice"""
        so = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'payment_term_id': self.payment_term.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 10.0,
                'price_unit': 100.0,
            })]
        })
        so.action_confirm()
        self.assertEqual(len(so.invoice_ids), 1, "Advance invoice should be generated")
        self.assertEqual(so.invoice_ids[0].amount_total, 300.0, "Advance invoice should be exactly 30% ($300)")

    def test_02_delivery_validation_block(self):
        """Test that delivery is blocked if advance is unpaid"""
        so = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'payment_term_id': self.payment_term.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 10.0,
                'price_unit': 100.0,
            })]
        })
        so.action_confirm()
        picking = so.picking_ids[0]
        
        with self.assertRaises(UserError):
            picking.button_validate()

    def test_03_delivery_validation_success_and_final_invoice(self):
        """Test that delivery succeeds after payment and creates final invoice"""
        so = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'payment_term_id': self.payment_term.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 10.0,
                'price_unit': 100.0,
            })]
        })
        so.action_confirm()
        
        # Pay the advance invoice
        adv_invoice = so.invoice_ids[0]
        adv_invoice.action_post()
        self.env['account.payment.register'].with_context(active_model='account.move', active_ids=adv_invoice.ids).create({
            'amount': 300.0,
        })._create_payments()
        
        # Validate delivery
        picking = so.picking_ids[0]
        for move in picking.move_ids:
            move.quantity = 10.0
            move.picked = True
        picking.button_validate()
        
        # Verify final invoice is generated
        self.assertEqual(len(so.invoice_ids), 2, "Final invoice should be generated upon delivery")
        final_invoice = so.invoice_ids.filtered(lambda inv: inv.id != adv_invoice.id)
        
        # Verify down payment deduction line exists
        has_deduction = any(line.price_subtotal < 0 for line in final_invoice.invoice_line_ids)
        self.assertTrue(has_deduction, "Down payment should be deducted from the final invoice")
