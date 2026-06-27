from odoo import models, fields

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    cash_buffer_threshold = fields.Float(
        string='Minimum Buffer to be kept',
        config_parameter='cash_buffer_app.buffer_threshold',
        default=50000.0
    )
