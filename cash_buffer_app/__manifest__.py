# -*- coding: utf-8 -*-
{
    'name': "Liquidity Manager UCS",
    'summary': """
        Interactive cash flow scenario planner and bank buffer manager.
    """,
    'description': """
        This app provides a scenario planner to ensure your bank balance never drops below 50,000 Rs.
        - Shows current bank balance.
        - Lists vendor bills with checkboxes to simulate payments (What-If game).
        - Alerts if the selected payments drop the balance below the 50k threshold.
        - Lists customer invoices to send quick reminders.
    """,
    'author': 'Uncanny Consulting Services LLP',
    'website': 'https://uncannycs.com',
    'maintainer': 'Uncanny Consulting Services LLP',
    'category': 'Accounting',
    'version': '19.0.1.0.0',
    'depends': ['base', 'account'],
    'data': [
        'security/ir.model.access.csv',
        'data/email_templates.xml',
        # 'data/demo_data.xml',
        'views/scenario_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'demo': [
    ],
    'assets': {
        'web.assets_backend': [
            'cash_buffer_app/static/src/css/dashboard.css',
            'cash_buffer_app/static/src/xml/dashboard.xml',
            'cash_buffer_app/static/src/js/dashboard.js',
        ],
    },
    'application': True,
    'installable': True,
    'license': 'LGPL-3',
}
