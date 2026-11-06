from django.test import SimpleTestCase

from posts.markdown import render_markdown


class RenderMarkdownTests(SimpleTestCase):
    def test_renders_basic_markdown(self):
        html = render_markdown("## 見出し\n\n- a\n- **b**")
        self.assertIn("<h2>見出し</h2>", html)
        self.assertIn("<li><strong>b</strong></li>", html)

    def test_strips_script(self):
        self.assertNotIn("<script", render_markdown("x<script>alert(1)</script>"))

    def test_strips_javascript_href(self):
        self.assertNotIn("javascript:", render_markdown("[x](javascript:alert(1))"))

    def test_keeps_safe_link_and_image(self):
        html = render_markdown("[a](https://e.com) ![b](/media/c.png)")
        self.assertIn('href="https://e.com"', html)
        self.assertIn('src="/media/c.png"', html)
