from django.test import TestCase


class SupportPageTests(TestCase):
    def test_korea_and_japan_tables(self):
        html = self.client.get("/support/").content.decode()
        self.assertEqual(html.count('class="support-table"'), 3)   # Taiwan, Korea, Japan
        for text in ("ソウル特別市", "ハローワーク", "地域障害者職業センター",
                     'href="https://snabi.jp/ikou/13"', 'href="https://www.jeed.go.jp/location/chiiki/"'):
            self.assertIn(text, html)

    def test_translated(self):
        self.assertContains(self.client.get("/support/?lang=ko"), "지역장애인직업센터")
        self.assertContains(self.client.get("/support/?lang=zh-hant"), "地區身心障礙者職業中心")

    def test_taiwan_table_uses_the_same_layout(self):
        html = self.client.get("/support/").content.decode()
        taiwan = html.split('id="taiwan"')[1].split('id="korea"')[0]
        self.assertIn('<table class="support-table">', taiwan)
        self.assertEqual(taiwan.count("<tr>"), 7)   # header + 6 programmes
        self.assertIn('href="https://sps.mohw.gov.tw/mhs"', taiwan)
        self.assertIn('lang="zh-Hant">特殊教育</span>', taiwan)   # original name for non-Chinese readers
        self.assertNotIn("準備中です", html)
        self.assertNotIn("現時点ではありません", html)              # intro paragraph removed

    def test_taiwan_in_chinese_shows_the_official_names_once(self):
        html = self.client.get("/support/?lang=zh-hant").content.decode()
        self.assertIn("15-45歲青壯世代心理健康支持方案", html)
        self.assertNotIn('lang="zh-Hant">', html)
