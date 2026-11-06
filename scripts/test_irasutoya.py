import unittest

from scripts.irasutoya import full_size, parse_results

SAMPLE = """
<a href='https://www.irasutoya.com/2013/11/blog-post_9684.html'><script type='text/javascript'>
document.write(bp_thumbnail_resize("https://blogger.googleusercontent.com/img/b/AAA/s72-c/nebou_man.png","寝坊をした人のイラスト"));
</script></a>
<a href='https://www.irasutoya.com/2016/01/blog-post_1.html'><script type='text/javascript'>
document.write(bp_thumbnail_resize("https://blogger.googleusercontent.com/img/b/BBB/s72-c/nesugosu_woman.png","寝過ごした人のイラスト&#65288;女性&#65289;"));
</script></a>
"""


class ParseTests(unittest.TestCase):
    def test_parses_title_page_and_image(self):
        r = parse_results(SAMPLE)
        self.assertEqual(len(r), 2)
        self.assertEqual(r[0]["title"], "寝坊をした人のイラスト")
        self.assertEqual(r[0]["page"], "https://www.irasutoya.com/2013/11/blog-post_9684.html")
        self.assertTrue(r[0]["image"].endswith("/s800/nebou_man.png"))

    def test_unescapes_title(self):
        self.assertEqual(parse_results(SAMPLE)[1]["title"], "寝過ごした人のイラスト（女性）")

    def test_full_size_swaps_thumbnail_segment(self):
        self.assertEqual(full_size("https://x/img/s72-c/a.png"), "https://x/img/s800/a.png")


if __name__ == "__main__":
    unittest.main()
