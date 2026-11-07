from django.contrib import admin, messages
from django import forms
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet

from posts.models import Audience, Category, Choice, Post, Question
from posts.qr import share_url


class ChoiceInlineFormSet(BaseInlineFormSet):
    """A single-choice question needs >= 2 choices and exactly one correct answer."""

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        live = [
            f.cleaned_data for f in self.forms
            if f.cleaned_data and not f.cleaned_data.get("DELETE") and f.cleaned_data.get("text")
        ]
        if len(live) < 2:
            raise ValidationError("選択肢は2つ以上必要です。")
        if sum(1 for d in live if d.get("is_correct")) != 1:
            raise ValidationError("正解はちょうど1つ選んでください。")


class ChoiceInline(admin.TabularInline):
    model = Choice
    formset = ChoiceInlineFormSet
    extra = 3


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "order")
    list_editable = ("order",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Audience)
class AudienceAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "tagline", "order")
    list_editable = ("order",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "post", "order")
    list_filter = ("post",)
    inlines = [ChoiceInline]


class QuestionInline(admin.StackedInline):
    model = Question
    fields = ("text", "explanation", "order")
    extra = 0
    show_change_link = True  # choices are edited on the question's own page


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "status", "published_at")
    list_filter = ("category", "audiences", "status")
    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "audiences":
            kwargs["widget"] = forms.CheckboxSelectMultiple
        return super().formfield_for_manytomany(db_field, request, **kwargs)
    search_fields = ("title",)
    prepopulated_fields = {"slug": ("title",)}
    inlines = [QuestionInline]

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = extra_context or {}
        post = self.get_object(request, object_id)
        if post is not None:
            extra_context["share_url"] = share_url(post)
            if request.method == "GET":
                self._warn_incomplete_questions(request, post)
        return super().change_view(request, object_id, form_url, extra_context)

    def _warn_incomplete_questions(self, request, post):
        incomplete = [
            q.text for q in post.questions.prefetch_related("choices")
            if len(q.choices.all()) < 2 or sum(c.is_correct for c in q.choices.all()) != 1
        ]
        if incomplete:
            messages.warning(
                request,
                "選択肢が未設定の問題があります（記事には表示されません）："
                + "、".join(incomplete)
                + "。各問題の「変更」から選択肢を追加してください。",
            )
