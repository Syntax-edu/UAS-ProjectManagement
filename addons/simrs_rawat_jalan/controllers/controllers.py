# from odoo import http


# class SimrsRawatJalan(http.Controller):
#     @http.route('/simrs_rawat_jalan/simrs_rawat_jalan', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/simrs_rawat_jalan/simrs_rawat_jalan/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('simrs_rawat_jalan.listing', {
#             'root': '/simrs_rawat_jalan/simrs_rawat_jalan',
#             'objects': http.request.env['simrs_rawat_jalan.simrs_rawat_jalan'].search([]),
#         })

#     @http.route('/simrs_rawat_jalan/simrs_rawat_jalan/objects/<model("simrs_rawat_jalan.simrs_rawat_jalan"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('simrs_rawat_jalan.object', {
#             'object': obj
#         })

