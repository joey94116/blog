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

    def test_h1_is_demoted_to_h2(self):
        self.assertIn("<h2>見出し</h2>", render_markdown("# 見出し\n\n本文"))

    def test_deep_headings_are_capped_at_h3(self):
        html = render_markdown("#### 小見出し")
        self.assertIn("<h3>小見出し</h3>", html)

    def test_paragraph_size_classes_are_kept(self):
        html = render_markdown("大きい段落\n{: .large }\n\n小さい段落\n{: .small }")
        self.assertIn('<p class="large">大きい段落</p>', html)
        self.assertIn('<p class="small">小さい段落</p>', html)

    def test_other_classes_and_attributes_are_removed(self):
        html = render_markdown('段落\n{: .evil style="color:red" onclick="x()" }')
        self.assertNotIn("evil", html)
        self.assertNotIn("style", html)
        self.assertNotIn("onclick", html)
