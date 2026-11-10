from django.contrib import admin, messages
from django import forms
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet
from modeltranslation.admin import (
    TabbedDjangoJqueryTranslationAdmin as TranslationAdmin,  # language tabs per field
    TranslationStackedInline,
    TranslationTabularInline,
)

from django.conf import settings
from django.http import HttpResponseRedirect
from django.urls import reverse

from posts.models import Audience, Category, Choice, Post, Question
from posts.qr import share_url
from posts.translate import LANGS, TranslationError, detect_source, translate_post

LANG_SUFFIXES = [suffix for suffix, _ in LANGS.values()]


class AnyLanguageForm(forms.ModelForm):
    """Posts can be written in any one site language: each field listed in
    any_language_fields needs text in at least one language, not in Japanese
    specifically."""

    any_language_fields: tuple = ()

    def clean(self):
        cleaned = super().clean()
        for field in self.any_language_fields:
            names = [f"{field}_{s}" for s in LANG_SUFFIXES if f"{field}_{s}" in self.fields]
            if names and not any(cleaned.get(n) for n in names):
                self.add_error(names[0], "Fill this in for at least one language.")
        return cleaned


class PostForm(AnyLanguageForm):
    any_language_fields = ("title", "summary", "body")


class QuestionForm(AnyLanguageForm):
    any_language_fields = ("text",)


class AnyLanguageAdminMixin:
    """modeltranslation makes the Japanese field required; AnyLanguageForm
    takes over that check, so every language field starts optional."""

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if field is not None and getattr(db_field, "translated_field", None) is not None:
            field.required = False
        return field


class ChoiceInlineFormSet(BaseInlineFormSet):
    """A single-choice question needs >= 2 choices and exactly one correct answer."""

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        live = [
            f.cleaned_data for f in self.forms
            if f.cleaned_data and not f.cleaned_data.get("DELETE")
            and any(f.cleaned_data.get(f"text_{s}") for s in LANG_SUFFIXES)
        ]
        if len(live) < 2:
            raise ValidationError("A question needs at least 2 choices.")
        if sum(1 for d in live if d.get("is_correct")) != 1:
            raise ValidationError("Mark exactly one choice as correct.")


class ChoiceInline(AnyLanguageAdminMixin, TranslationTabularInline):
    model = Choice
    formset = ChoiceInlineFormSet
    extra = 3


@admin.register(Category)
class CategoryAdmin(TranslationAdmin):
    list_display = ("name", "slug", "order")
    list_editable = ("order",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Audience)
class AudienceAdmin(TranslationAdmin):
    list_display = ("name", "slug", "tagline", "order")
    list_editable = ("order",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Question)
class QuestionAdmin(AnyLanguageAdminMixin, TranslationAdmin):
    form = QuestionForm
    list_display = ("text", "post", "order")
    list_filter = ("post",)
    inlines = [ChoiceInline]


class QuestionInline(AnyLanguageAdminMixin, TranslationStackedInline):
    model = Question
    form = QuestionForm
    fields = ("text", "explanation", "order")
    extra = 0
    show_change_link = True  # choices are edited on the question's own page


@admin.register(Post)
class PostAdmin(AnyLanguageAdminMixin, TranslationAdmin):
    form = PostForm
    list_display = ("title", "category", "status", "published_at")
    list_filter = ("category", "audiences", "status")
    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "audiences":
            kwargs["widget"] = forms.CheckboxSelectMultiple
        return super().formfield_for_manytomany(db_field, request, **kwargs)
    search_fields = ("title",)
    # Whichever title is typed first fills the slug.
    prepopulated_fields = {"slug": ("title_ja", "title_zh_hant", "title_ko")}
    inlines = [QuestionInline]

    def _translate_context(self):
        return {"translate_enabled": bool(settings.GEMINI_API_KEY)}

    def add_view(self, request, form_url="", extra_context=None):
        extra_context = {**(extra_context or {}), **self._translate_context()}
        return super().add_view(request, form_url, extra_context)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = {**(extra_context or {}), **self._translate_context()}
        post = self.get_object(request, object_id)
        if post is not None:
            extra_context["share_url"] = share_url(post)
            extra_context["preview_langs"] = settings.LANGUAGES
            if request.method == "GET":
                self._warn_incomplete_questions(request, post)
        return super().change_view(request, object_id, form_url, extra_context)

    # "Save & translate" button. The admin saves inside a database transaction;
    # calling Gemini (tens of seconds) inside it would keep SQLite write-locked
    # and make any other save fail with "database is locked". So response_*
    # only remembers the saved post, and the translation runs in
    # changeform_view after the transaction has committed.
    def response_add(self, request, obj, post_url_continue=None):
        if "_translate" in request.POST:
            request._translate_post = obj
            return HttpResponseRedirect(reverse("admin:posts_post_change", args=[obj.pk]))
        return super().response_add(request, obj, post_url_continue)

    def response_change(self, request, obj):
        if "_translate" in request.POST:
            request._translate_post = obj
            return HttpResponseRedirect(reverse("admin:posts_post_change", args=[obj.pk]))
        return super().response_change(request, obj)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        response = super().changeform_view(request, object_id, form_url, extra_context)
        post = getattr(request, "_translate_post", None)
        if post is not None:  # saved and committed; now it is safe to wait on Gemini
            self._translate(request, post)
        return response

    def _translate(self, request, obj):
        names = dict(settings.LANGUAGES)
        try:
            source = detect_source(obj)
            filled, targets = translate_post(obj, source)
        except TranslationError as e:
            messages.error(request, f"Saved, but translation failed: {e}")
        else:
            if filled:
                messages.success(request, (
                    f"Saved and translated from {names[source]} into "
                    f"{' / '.join(names[t] for t in targets)} ({filled} fields). "
                    "Check the new text below and use the preview links before publishing."))
            else:
                messages.info(request, "Saved. Nothing to translate: the other languages were already filled in.")

    def _warn_incomplete_questions(self, request, post):
        incomplete = [
            q.text for q in post.questions.prefetch_related("choices")
            if len(q.choices.all()) < 2 or sum(c.is_correct for c in q.choices.all()) != 1
        ]
        if incomplete:
            messages.warning(
                request,
                "Some questions have no valid choices yet and are hidden from the post: "
                + ", ".join(incomplete)
                + ". Open each question's \"Change\" link to add choices.",
            )
