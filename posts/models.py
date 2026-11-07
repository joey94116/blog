from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property

from posts.markdown import render_markdown


class Category(models.Model):
    name = models.CharField("名前", max_length=40)
    slug = models.SlugField("スラッグ", unique=True)
    order = models.PositiveIntegerField("並び順", default=0)

    class Meta:
        verbose_name = "カテゴリ"
        verbose_name_plural = "カテゴリ"
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("posts:category", args=[self.slug])


class Audience(models.Model):
    """Who a post is written for (本人, 保護者, ...). A post can have several."""

    name = models.CharField("名前", max_length=40)
    slug = models.SlugField("スラッグ", unique=True)
    tagline = models.CharField("ひとこと", max_length=80, blank=True)
    order = models.PositiveIntegerField("並び順", default=0)

    class Meta:
        verbose_name = "対象"
        verbose_name_plural = "対象"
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
        DRAFT = "draft", "下書き"
        PUBLISHED = "published", "公開"

    title = models.CharField("タイトル", max_length=120)
    slug = models.SlugField("スラッグ", unique=True, allow_unicode=True)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="posts", verbose_name="カテゴリ")
    audiences = models.ManyToManyField(
        Audience, blank=True, related_name="posts", verbose_name="対象",
        help_text="この記事が向いている立場をすべて選んでください。")
    summary = models.CharField("概要", max_length=200)
    body = models.TextField("本文", help_text="Markdown で記述します。")
    cover = models.ImageField("カバー画像", upload_to="covers/", blank=True)
    status = models.CharField("状態", max_length=10, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField("公開日時", null=True, blank=True)
    created_at = models.DateTimeField("作成日時", auto_now_add=True)
    updated_at = models.DateTimeField("更新日時", auto_now=True)

    objects = PostQuerySet.as_manager()

    class Meta:
        verbose_name = "記事"
        verbose_name_plural = "記事"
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
    post = models.ForeignKey(Post, related_name="questions", on_delete=models.CASCADE, verbose_name="記事")
    text = models.CharField("問題文", max_length=300)
    explanation = models.TextField("解説", blank=True)
    order = models.PositiveIntegerField("並び順", default=0)

    class Meta:
        verbose_name = "問題"
        verbose_name_plural = "問題"
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return self.text


class Choice(models.Model):
    question = models.ForeignKey(Question, related_name="choices", on_delete=models.CASCADE, verbose_name="問題")
    text = models.CharField("選択肢", max_length=200)
    is_correct = models.BooleanField("正解", default=False)

    class Meta:
        verbose_name = "選択肢"
        verbose_name_plural = "選択肢"
        ordering = ["id"]

    def __str__(self) -> str:
        return self.text
