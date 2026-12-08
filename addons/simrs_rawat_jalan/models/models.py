# from odoo import models, fields, api


# class simrs_rawat_jalan(models.Model):
#     _name = 'simrs_rawat_jalan.simrs_rawat_jalan'
#     _description = 'simrs_rawat_jalan.simrs_rawat_jalan'

#     name = fields.Char()
#     value = fields.Integer()
#     value2 = fields.Float(compute="_value_pc", store=True)
#     description = fields.Text()
#
#     @api.depends('value')
#     def _value_pc(self):
#         for record in self:
#             record.value2 = float(record.value) / 100

