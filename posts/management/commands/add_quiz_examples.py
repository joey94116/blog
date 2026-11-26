"""Add the example quiz for the article on clear teaching (わかりやすい教え方):
one "put in order" question and two classroom scenarios, in Japanese.
Use the admin's Translate button on the post afterwards for Korean/Chinese.

    python manage.py add_quiz_examples <post-slug>

Questions the post already has (same Japanese text) are skipped, so running
it twice adds nothing.
"""

from django.core.management.base import BaseCommand, CommandError

from posts.models import Choice, Post, Question

ORDER, SCENARIO = Question.Kind.ORDER, Question.Kind.SCENARIO

# (kind, question, [(choice, correct, student's reaction)])
# For "order" the choices are listed in the correct order.
QUESTIONS = [
    (ORDER,
     "「教科書の30ページを読んで、大切なところをまとめてください」を、"
     "生徒が取り組みやすい手順に分けました。正しい順番に並べてください。",
     [("教科書の30ページを読む", False, ""),
      ("大切だと思う言葉を三つ探す", False, ""),
      ("その言葉をノートに書く", False, ""),
      ("それぞれの意味を一文でまとめる", False, "")]),
    (SCENARIO,
     "説明のあと、ある生徒の手が止まっています。どう声をかけますか？",
     [("さっき説明したよね？", False, "……どこからわからないのかも、わからない。"),
      ("まず、教科書の30ページを開こうか。", True, "開けた！次は何をすればいい？"),
      ("もっと集中しようね。", False, "集中してるつもりなんだけど……。")]),
    (SCENARIO,
     "説明が終わりました。生徒が本当に理解できたか確かめたいとき、どうしますか？",
     [("わかった？", False, "うん……（本当はよくわからないけど）"),
      ("じゃあ、一つ目を一緒にやってみよう。", True, "あ、ここがわからなかった！聞いてもいい？"),
      ("わからなかったら、あとで聞きに来てね。", False, "（あとで聞きに行くの、ちょっとはずかしいな……）")]),
]


class Command(BaseCommand):
    help = "Add the example put-in-order and scenario questions to a post."

    def add_arguments(self, parser):
        parser.add_argument("slug", help="the post's slug (the part after /p/ in its URL)")

    def handle(self, *args, slug, **options):
        try:
            post = Post.objects.get(slug=slug)
        except Post.DoesNotExist:
            raise CommandError(f"No post with the slug '{slug}'.")
        existing = set(post.questions.values_list("text_ja", flat=True))
        added = 0
        for kind, text, choices in QUESTIONS:
            if text in existing:
                self.stdout.write(f"  already there: {text[:30]}…")
                continue
            q = Question.objects.create(post=post, kind=kind, text_ja=text)
            Choice.objects.bulk_create(
                Choice(question=q, text_ja=t, is_correct=ok, reaction_ja=r) for t, ok, r in choices)
            added += 1
        self.stdout.write(self.style.SUCCESS(
            f"Done: {added} question(s) added to '{post.slug}'. "
            "Open the post in the admin and press Translate for Korean/Chinese."))
