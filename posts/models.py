from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property

from posts.markdown import render_markdown


class Category(models.Model):
    name = models.CharField("name", max_length=40)
    slug = models.SlugField("slug", unique=True)
    order = models.PositiveIntegerField("order", default=0)

    class Meta:
        verbose_name = "category"
        verbose_name_plural = "categories"
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("posts:category", args=[self.slug])


class Audience(models.Model):
    """Who a post is written for (本人, 保護者, ...). A post can have several."""

    name = models.CharField("name", max_length=40)
    slug = models.SlugField("slug", unique=True)
    tagline = models.CharField("tagline", max_length=80, blank=True)
    order = models.PositiveIntegerField("order", default=0)

    class Meta:
        verbose_name = "audience"
        verbose_name_plural = "audiences"
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("posts:audience", args=[self.slug])


class PostQuerySet(models.QuerySet):
    def published(self):
        return self.filter(
            status=Post.Status.PUBLISHED,
            published_at__lte=timezone.now(),
        ).order_by("-published_at")


class Post(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    title = models.CharField("title", max_length=120)
    slug = models.SlugField("slug", unique=True, allow_unicode=True)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="posts", verbose_name="category")
    audiences = models.ManyToManyField(
        Audience, blank=True, related_name="posts", verbose_name="audiences",
        help_text="Tick everyone this post is written for.")
    summary = models.CharField("summary", max_length=200, help_text=(
        "One or two sentences. Shown only on the post page, under the title as its "
        "lead paragraph (and in link previews)."))
    body = models.TextField("body", help_text="Written in Markdown.")
    cover = models.ImageField("cover image", upload_to="covers/", blank=True)
    status = models.CharField("status", max_length=10, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField("published at", null=True, blank=True)
    created_at = models.DateTimeField("created at", auto_now_add=True)
    updated_at = models.DateTimeField("updated at", auto_now=True)

    objects = PostQuerySet.as_manager()

    class Meta:
        verbose_name = "post"
        verbose_name_plural = "posts"
        ordering = ["-published_at", "-created_at"]

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("posts:detail", args=[self.slug])

    @cached_property
    def body_html(self) -> str:
        return render_markdown(self.body)


class Question(models.Model):
    class Kind(models.TextChoices):
        CHOICE = "choice", "Multiple choice — pick the one correct answer"
        ORDER = "order", "Put in order — readers tap the choices into the right order"
        SCENARIO = "scenario", "Classroom scenario — pick the best response to a classroom scene"

    post = models.ForeignKey(Post, related_name="questions", on_delete=models.CASCADE, verbose_name="post")
    kind = models.CharField(
        "type", max_length=10, choices=Kind.choices, default=Kind.CHOICE,
        help_text=(
            "Put in order: enter the choices in the correct order; readers get them shuffled "
            "and “correct” is ignored. Scenario: write the scene as the question and mark the "
            "best response as correct."))
    text = models.CharField("question", max_length=300)
    explanation = models.TextField("explanation", blank=True)
    order = models.PositiveIntegerField("order", default=0)

    class Meta:
        verbose_name = "question"
        verbose_name_plural = "questions"
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return self.text

    def save(self, *args, **kwargs):
        # Not edited in the admin: a new question goes after the post's existing ones.
        if self._state.adding and not self.order and self.post_id:
            last = Question.objects.filter(post_id=self.post_id).aggregate(m=models.Max("order"))["m"]
            self.order = (last or 0) + 1
        super().save(*args, **kwargs)


class Choice(models.Model):
    question = models.ForeignKey(Question, related_name="choices", on_delete=models.CASCADE, verbose_name="question")
    text = models.CharField("choice", max_length=200)
    is_correct = models.BooleanField("correct", default=False)

    class Meta:
        verbose_name = "choice"
        verbose_name_plural = "choices"
        ordering = ["id"]

    def __str__(self) -> str:
        return self.text


class NoticeQuerySet(models.QuerySet):
    def current(self):
        """Notices visitors see now: switched on and inside their (optional) dates."""
        now = timezone.now()
        return (self.filter(is_active=True)
                .filter(models.Q(starts_at__isnull=True) | models.Q(starts_at__lte=now))
                .filter(models.Q(ends_at__isnull=True) | models.Q(ends_at__gt=now))
                .order_by("-created_at"))


class Notice(models.Model):
    """The notice board: a popup listing the current notices, shown to each
    visitor until they close it (and again after a notice is added or edited)."""
    class Style(models.TextChoices):
        NORMAL = "normal", "Normal"
        CAMPAIGN = "campaign", "Campaign — bright, with a gift banner; a numbered list becomes step cards"

    title = models.CharField("title", max_length=100)
    style = models.CharField("style", max_length=10, choices=Style.choices, default=Style.NORMAL)
    body = models.TextField("body", blank=True, help_text=(
        "Markdown, like a post body. In the campaign style, write the steps as a numbered "
        "list (1. … 2. … 3. …) and they are drawn as step cards."))
    button_label = models.CharField("button text", max_length=40, blank=True,
                                    help_text="Optional, e.g. クイズに挑戦する. Needs a button link.")
    button_url = models.CharField("button link", max_length=300, blank=True,
                                  help_text="A page on this site (/p/<slug>/) or a full https:// address.")
    is_active = models.BooleanField("show on the site", default=True)
    starts_at = models.DateTimeField("show from", null=True, blank=True,
                                     help_text="Leave empty to show it right away.")
    ends_at = models.DateTimeField("show until", null=True, blank=True,
                                   help_text="Leave empty to keep showing it.")
    created_at = models.DateTimeField("created", auto_now_add=True)
    updated_at = models.DateTimeField("updated", auto_now=True)

    objects = NoticeQuerySet.as_manager()

    class Meta:
        verbose_name = "notice"
        verbose_name_plural = "notices"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title

    @property
    def is_campaign(self) -> bool:
        return self.style == self.Style.CAMPAIGN

    @cached_property
    def body_html(self) -> str:
        return render_markdown(self.body)
