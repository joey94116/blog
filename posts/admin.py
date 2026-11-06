from django.contrib import admin
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet

from posts.models import Choice, Post, Question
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
    list_display = ("title", "status", "published_at")
    list_filter = ("status",)
    search_fields = ("title",)
    prepopulated_fields = {"slug": ("title",)}
    inlines = [QuestionInline]

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = extra_context or {}
        post = self.get_object(request, object_id)
        if post is not None:
            extra_context["share_url"] = share_url(post)
        return super().change_view(request, object_id, form_url, extra_context)
