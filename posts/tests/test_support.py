from django.test import TestCase


class SupportPageTests(TestCase):
    def test_korea_and_japan_tables(self):
        html = self.client.get("/support/").content.decode()
        self.assertEqual(html.count('class="support-table"'), 2)
        for text in ("ソウル特別市", "ハローワーク", "地域障害者職業センター",
                     'href="https://snabi.jp/ikou/13"', 'href="https://www.jeed.go.jp/location/chiiki/"'):
            self.assertIn(text, html)
        self.assertNotIn("準備中です", html.split('id="korea"')[1])   # only Taiwan is still empty

    def test_translated(self):
        self.assertContains(self.client.get("/support/?lang=ko"), "지역장애인직업센터")
        self.assertContains(self.client.get("/support/?lang=zh-hant"), "地區身心障礙者職業中心")
