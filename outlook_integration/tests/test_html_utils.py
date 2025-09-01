from django.test import SimpleTestCase

from outlook_integration.utils.html import sanitize_html, rewrite_cid_links


class HtmlUtilsTests(SimpleTestCase):
    def test_sanitize_html_basic(self):
        dirty = '<script>alert(1)</script><p>Hello <a href="http://x" onclick="evil()">link</a></p>'
        clean = sanitize_html(dirty)
        self.assertNotIn('<script>', clean)
        self.assertIn('<p>', clean)
        self.assertIn('<a href="http://x"', clean)
        self.assertNotIn('onclick=', clean)

    def test_rewrite_cid_links(self):
        html = '<img src="cid:ABC123" />'
        out = rewrite_cid_links(html, {"ABC123": "/api/attachments/1/download"})
        self.assertIn('/api/attachments/1/download', out)
