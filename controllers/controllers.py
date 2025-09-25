import base64
import uuid
from urllib.parse import quote

from odoo import http
from odoo.http import request
from werkzeug.utils import secure_filename


class FileServerController(http.Controller):

    def _json(self, payload, status=200):
        return request.make_json_response(payload, status=status)

    def _build_url(self, att, filename_hint=None, download=True):
        base_url = request.env["ir.config_parameter"].sudo().get_param("web.base.url") or ""
        safe_name = quote(filename_hint or att.name or "file")
        dl = "1" if download else "0"
        return f"{base_url}/web/content/{att.id}/{safe_name}?download={dl}"

    @http.route("/api/file/upload", type="http", auth="public", methods=["POST"], csrf=False)
    def upload(self, **kwargs):
        upfile = request.httprequest.files.get("file")
        if not upfile:
            return self._json({"status": "error", "message": "Thiếu file (form field 'file')"}, 400)

        data_bytes = upfile.read()
        if not data_bytes:
            return self._json({"status": "error", "message": "File rỗng"}, 400)

        original_name = upfile.filename or "uploaded.bin"
        safe_original = secure_filename(original_name) or "uploaded.bin"
        mimetype = upfile.mimetype or "application/octet-stream"

        Att = request.env["ir.attachment"].sudo()
        unique_name = None
        while True:
            candidate = f"{uuid.uuid4().hex}_{safe_original}"
            if not Att.search([("name", "=", candidate)], limit=1):
                unique_name = candidate
                break

        Att.create({
            "name": unique_name,
            "mimetype": mimetype,
            "type": "binary",
            "datas": base64.b64encode(data_bytes),
            "public": True,        # tạm thời; production thì cân nhắc access_token
            "res_model": False,
            "res_id": 0,
        })

        return self._json({"filename": unique_name}, status=201)

    @http.route("/api/file/get-url", type="http", auth="public", methods=["GET"], csrf=False)
    def get_file_url(self, **kwargs):
        filename = (
            kwargs.get("filename")
            or kwargs.get("file_name")
            or kwargs.get("name")
        )

        if not filename:
            return self._json({"status": "error", "message": "Thiếu tham số 'filename'"}, 400)

        att = (
            request.env["ir.attachment"].sudo().search([("name", "=", filename)], limit=1)
        )

        if not att:
            return self._json({"status": "error", "message": "Không tìm thấy file với tên đã cung cấp"}, 404)

        url = self._build_url(att, filename_hint=att.name, download=True)
        return self._json({"status": "ok", "url": url})
