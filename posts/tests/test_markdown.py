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

    def test_list_right_after_a_line_of_text(self):
        html = render_markdown("気をつけること\n- 短く話す\n- 待つ")
        self.assertIn("<p>気をつけること</p>", html)
        self.assertIn("<ul>\n<li>短く話す</li>\n<li>待つ</li>\n</ul>", html)

    def test_numbered_list_right_after_text(self):
        self.assertIn("<ol>", render_markdown("手順\n1. 起きる\n2. 飲む"))

    def test_single_line_break_is_kept(self):
        self.assertIn("一行目<br>\n二行目", render_markdown("一行目\n二行目"))

    def test_hyphen_inside_code_block_is_left_alone(self):
        html = render_markdown("例\n```\nx\n- not a list\n```")
        self.assertNotIn("<li>", html)
        self.assertIn("- not a list", html)

    def test_list_item_continuation_does_not_split_the_list(self):
        html = render_markdown("- a\n  続き\n- b")
        self.assertEqual(html.count("<ul>"), 1)

    def test_text_after_a_list_is_not_part_of_the_last_item(self):
        html = render_markdown("- a\n- b\nおわりに")
        self.assertIn("<li>b</li>\n</ul>\n<p>おわりに</p>", html)

    def test_bold_with_spaces_inside_the_markers(self):
        for text in ("** 굵게**", "**굵게 **", "** 굵게 **", "**　太字　**"):
            self.assertIn("<strong>", render_markdown(text), text)
        self.assertIn("<strong>굵게</strong>", render_markdown("** 굵게 **"))

    def test_two_bold_runs_on_one_line_stay_separate(self):
        html = render_markdown("**가** 그리고 ** 나 **")
        self.assertIn("<strong>가</strong> 그리고 <strong>나</strong>", html)

    def test_bold_fix_leaves_code_alone(self):
        self.assertIn("<code>** x **</code>", render_markdown("`** x **`"))
        self.assertIn("** y **", render_markdown("```\n** y **\n```"))

    def test_hashtag_at_line_start_is_not_a_heading(self):
        self.assertEqual(render_markdown("#EIEIクイズ を付けて"), "<p>#EIEIクイズ を付けて</p>")
        self.assertIn("<li>#EIEIクイズ を付けて</li>", render_markdown("1. #EIEIクイズ を付けて"))

    def test_heading_still_needs_only_hash_and_space(self):
        self.assertIn("<h2>見出し</h2>", render_markdown("# 見出し"))
        self.assertIn("<h3>小見出し</h3>", render_markdown("### 小見出し"))

    def test_hashtag_fix_leaves_code_alone(self):
        self.assertIn("#code", render_markdown("```\n#code\n```"))
        self.assertNotIn("\\#", render_markdown("```\n#code\n```"))

    def test_bullet_in_front_of_a_number_is_a_numbered_item(self):
        html = render_markdown("- 1. 一\n- 2. 二\n- 3. #EIEIクイズ を付けて")
        self.assertIn("<ol>\n<li>一</li>\n<li>二</li>\n<li>#EIEIクイズ を付けて</li>\n</ol>", html)
        self.assertNotIn("<ul>", html)

    def test_plain_bullets_unchanged(self):
        self.assertIn("<ul>\n<li>りんご</li>", render_markdown("- りんご\n- みかん"))
