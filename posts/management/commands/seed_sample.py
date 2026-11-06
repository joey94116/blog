from django.core.management.base import BaseCommand
from django.db import transaction

from posts.models import Category, Choice, Post, Question

BODY = """\
目覚ましが鳴っても体が動かない。そんな朝は誰にでもあります。気合いで乗り切ろうとするより、**起きるまでの手順を小さく分ける**ほうがうまくいきます。

## まず「起きる」を三つに分ける

いきなり布団から出ようとすると、脳は大きな負担だと感じて抵抗します。次の三つに分けて、ひとつずつ片づけましょう。

1. 目を開けて、天井を十秒見る
2. 手足をゆっくり伸ばす
3. 上半身だけ起こして、水を一口飲む

ここまでできたら、もう半分は起きています。

## 光を先に入れる

人の体内時計は、朝の光を浴びることで切り替わります。起きる前にカーテンを少し開けておくか、タイマー付きの照明を使うと、目覚ましより先に体が準備を始めます。

- 寝る前にカーテンを数センチ開けておく
- 照明のタイマーを起床十五分前に設定する

## 前の晩にできること

朝の自分に期待しすぎないことも大切です。着る服と、朝いちばんに飲む水を枕元に用意しておくだけで、朝の判断がひとつ減ります。

> 朝がつらいのは意志が弱いからではありません。手順が大きすぎるだけです。

今夜ひとつだけ、明日の朝の自分のために準備をしてみてください。
"""

QUESTIONS = [
    (
        "起きられない朝に、この記事がまず勧めていることは何ですか。",
        "気合いではなく、起きるまでの手順を小さく分けることが出発点です。",
        [("気合いで一気に起き上がる", False), ("起きるまでの手順を小さく分ける", True), ("目覚ましの数を増やす", False)],
    ),
    (
        "体内時計の切り替えに役立つものとして紹介されているのは何ですか。",
        "朝の光を浴びることで体内時計が切り替わります。カーテンや照明のタイマーで光を先に入れましょう。",
        [("朝の光", True), ("大きな音", False), ("冷たいシャワー", False)],
    ),
    (
        "前の晩にできる準備として挙げられているものはどれですか。",
        "着る服と水を枕元に用意しておくと、朝の判断がひとつ減ります。",
        [("夜ふかしして朝を短くする", False), ("朝食を作り置きする", False), ("服と水を枕元に用意する", True)],
    ),
]


class Command(BaseCommand):
    help = "動作確認用のサンプル記事を作成します。"

    @transaction.atomic
    def handle(self, *args, **options):
        if Post.objects.filter(slug="sample").exists():
            self.stdout.write("既に存在します: sample")
            return
        post = Post.objects.create(
            title="朝起きられない日の小さな対処法",
            slug="sample",
            category=Category.objects.get_or_create(slug="life", defaults={"name": "生活", "order": 2})[0],
            summary="目覚ましが鳴っても動けない朝に。起きるまでの手順を小さく分ける、三つの工夫。",
            body=BODY,
            status=Post.Status.PUBLISHED,
        )
        for order, (text, explanation, choices) in enumerate(QUESTIONS):
            q = Question.objects.create(post=post, text=text, explanation=explanation, order=order)
            Choice.objects.bulk_create(
                Choice(question=q, text=t, is_correct=c) for t, c in choices
            )
        self.stdout.write(self.style.SUCCESS("作成しました: /p/sample/"))
