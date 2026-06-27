# -*- coding: utf-8 -*-
{
    'name': 'Advanced Payment Terms',
    'version': '1.0',
    'category': 'Accounting/Localizations',
    'summary': 'Customize payment terms based on Sale Order and Delivery Date',
    'description': """
        Phase 1: Adds 'Based On' field to Payment Terms Lines.
        Phase 2: Automatically creates Down Payment Invoice upon SO confirmation for 'Sale Order' based terms.
        Phase 3: Blocks Delivery validation until advance payment is received.
    """,
    'author': 'UncannyCS',
    'depends': ['account', 'sale', 'sale_stock', 'stock'],
    'data': [
        'views/account_payment_term_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
