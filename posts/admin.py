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
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseNotAllowed, HttpResponseRedirect, JsonResponse
from django.urls import path, reverse
from django.utils.html import format_html

from posts.markdown import render_markdown
from posts.models import Audience, Category, Choice, Notice, Post, Question
from posts.qr import share_url
from posts.quiz import question_is_answerable
from posts.translate import LANGS, TranslationError, detect_source, has_text, translate_object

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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.fields:
            if name.startswith("body_"):
                self.fields[name].help_text = (
                    "Markdown. Use the toolbar for bold, italic, headings, lists and links. "
                    "A+ / A− make the paragraph under the cursor large or small; "
                    "the eye button previews it exactly as the site will show it.")



class CategoryForm(AnyLanguageForm):
    any_language_fields = ("name",)


class AudienceForm(AnyLanguageForm):
    any_language_fields = ("name",)


class QuestionForm(AnyLanguageForm):
    any_language_fields = ("text",)


class NoticeForm(AnyLanguageForm):
    any_language_fields = ("title",)

    def clean(self):
        data = super().clean()
        start, end = data.get("starts_at"), data.get("ends_at")
        if start and end and end <= start:
            self.add_error("ends_at", "“Show until” must be after “show from”.")
        url = (data.get("button_url") or "").strip()
        if url and not (url.startswith("/") and not url.startswith("//")) and not url.startswith(("https://", "http://")):
            self.add_error("button_url", "Use a page on this site (starting with /) or a full https:// address.")
        labels = [data.get(f"button_label_{s}") for s in LANG_SUFFIXES]
        if url and not any(labels):
            self.add_error("button_url", "Also write the button text.")
        if any(labels) and not url:
            self.add_error("button_url", "Add the link the button opens (or clear the button text).")
        return data


class AnyLanguageAdminMixin:
    """modeltranslation makes the Japanese field required; AnyLanguageForm
    takes over that check, so every language field starts optional."""

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if field is not None and getattr(db_field, "translated_field", None) is not None:
            field.required = False
        return field


class TranslateAdminMixin:
    """Adds the "Translate" button (see admin/posts/_translate_block.html).

    The admin saves inside a database transaction; calling Gemini (tens of
    seconds) inside it would keep SQLite write-locked and make any other save
    fail with "database is locked". So response_add/response_change only
    remember the saved object, and changeform_view translates it after the
    transaction has committed.
    """

    translate_success_hint = ""

    def _back_to_change_page(self, request, obj):
        request._translate_obj = obj
        meta = obj._meta
        return HttpResponseRedirect(reverse(f"admin:{meta.app_label}_{meta.model_name}_change", args=[obj.pk]))

    def response_add(self, request, obj, post_url_continue=None):
        if "_translate" in request.POST:
            return self._back_to_change_page(request, obj)
        return super().response_add(request, obj, post_url_continue)

    def response_change(self, request, obj):
        if "_translate" in request.POST:
            return self._back_to_change_page(request, obj)
        return super().response_change(request, obj)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        extra_context = {
            **(extra_context or {}),
            "translate_enabled": bool(settings.GEMINI_API_KEY),
            "show_save_and_continue": False,   # just Save / Save and add another
        }
        response = super().changeform_view(request, object_id, form_url, extra_context)
        obj = getattr(request, "_translate_obj", None)
        if obj is not None:  # saved and committed; now it is safe to wait on Gemini
            self._translate(request, obj)
        return response

    def _translate(self, request, obj):
        names = dict(settings.LANGUAGES)
        try:
            # The language selected in the admin's language bar is the source;
            # without one (or if it is empty) fall back to the fullest language.
            source = request.POST.get("_translate_source")
            if not has_text(obj, source):
                source = detect_source(obj)
            filled, targets = translate_object(obj, source)
        except TranslationError as e:
            messages.error(request, f"Saved, but translation failed: {e}")
        else:
            fix = getattr(obj, "markdown_fix", None)
            if fix == "fixed":
                messages.info(request, (
                    f"Repaired the Markdown of the {names[source]} body first (headings, bold, "
                    f"lists); your wording is unchanged. The translations use the repaired version."))
            elif fix == "rejected":
                diff = getattr(obj, "markdown_fix_diff", "")
                messages.warning(request, (
                    f"Gemini's Markdown repair also changed some wording (twice), so the "
                    f"{names[source]} body was left exactly as you wrote it"
                    + (f". It changed: {diff}" if diff else ".")
                    + " The translations were still made."))
            if filled:
                messages.success(request, (
                    f"Saved and translated from {names[source]}: replaced "
                    f"{' / '.join(names[t] for t in targets)} ({filled} fields). "
                    f"Check the new text below.{self.translate_success_hint}"))
            else:
                messages.warning(request, "Saved, but Gemini returned no text, so nothing was replaced. Try again.")


class ChoiceInlineFormSet(BaseInlineFormSet):
    """Every question needs >= 2 choices; multiple-choice and scenario questions
    also need exactly one correct answer (in "put in order" the order is the answer)."""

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
        if getattr(self.instance, "kind", None) == Question.Kind.ORDER:
            return   # every choice is a step; their order is the answer
        if sum(1 for d in live if d.get("is_correct")) != 1:
            raise ValidationError("Mark exactly one choice as correct.")


class ChoiceInline(AnyLanguageAdminMixin, TranslationTabularInline):
    model = Choice
    formset = ChoiceInlineFormSet
    extra = 3
    # question_kind.js hides "correct" for put-in-order questions.


@admin.register(Category)
class CategoryAdmin(TranslateAdminMixin, AnyLanguageAdminMixin, TranslationAdmin):
    form = CategoryForm
    list_display = ("name", "slug", "order")
    list_editable = ("order",)
    prepopulated_fields = {"slug": ("name_ja", "name_zh_hant", "name_ko")}


@admin.register(Audience)
class AudienceAdmin(TranslateAdminMixin, AnyLanguageAdminMixin, TranslationAdmin):
    form = AudienceForm
    list_display = ("name", "slug", "tagline", "order")
    list_editable = ("order",)
    prepopulated_fields = {"slug": ("name_ja", "name_zh_hant", "name_ko")}


@admin.register(Question)
class QuestionAdmin(TranslateAdminMixin, AnyLanguageAdminMixin, TranslationAdmin):
    form = QuestionForm
    list_display = ("text", "kind", "post")
    list_filter = ("post", "kind")
    radio_fields = {"kind": admin.VERTICAL}

    class Media:
        js = ("posts/admin/question_kind.js",)
        css = {"all": ("posts/admin/question_kind.css",)}
    # order is set automatically (new questions go last); the quiz shows a fixed
    # "pick the right answer" line, so authors no longer write an explanation.
    exclude = ("order", "explanation")
    inlines = [ChoiceInline]

    # Questions are added from their post's page ("Add a question", which passes
    # ?post=<id>), so the post is fixed here and saving goes back to that post.

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        field = form.base_fields["post"]
        if obj is None and request.GET.get("post"):
            # A disabled field takes its value from `initial`, also on submit.
            field.initial = request.GET["post"]
        if obj is not None or request.GET.get("post"):
            field.disabled = True   # shown, but not changeable
        return form

    def _post_page(self, obj):
        return reverse("admin:posts_post_change", args=[obj.post_id]) + "#questions-group"

    def response_add(self, request, obj, post_url_continue=None):
        response = super().response_add(request, obj, post_url_continue)
        return self._redirect_to_post(request, obj, response)

    def response_change(self, request, obj):
        response = super().response_change(request, obj)
        return self._redirect_to_post(request, obj, response)

    def delete_model(self, request, obj):
        request._question_post_id = obj.post_id   # remembered for response_delete
        super().delete_model(request, obj)

    def response_delete(self, request, obj_display, obj_id):
        response = super().response_delete(request, obj_display, obj_id)
        post_id = getattr(request, "_question_post_id", None)
        if post_id and response.status_code == 302:
            return HttpResponseRedirect(reverse("admin:posts_post_change", args=[post_id]) + "#questions-group")
        return response

    def _redirect_to_post(self, request, obj, response):
        if "_translate" in request.POST or "_continue" in request.POST or response.status_code != 302:
            return response
        if "_addanother" in request.POST:
            return HttpResponseRedirect(reverse("admin:posts_question_add") + f"?post={obj.post_id}")
        return HttpResponseRedirect(self._post_page(obj))


class QuestionInline(AnyLanguageAdminMixin, TranslationStackedInline):
    """The post page lists its questions with their choices; new questions are
    added with the "Add a question" button (they need choices, which can't be
    nested here)."""
    model = Question
    form = QuestionForm
    fields = ("text", "choices_summary", "delete_button")   # order is automatic (see Question.save)
    readonly_fields = ("choices_summary", "delete_button")
    extra = 0
    show_change_link = True  # choices are edited on the question's own page
    can_delete = False       # the Delete button below replaces the "Delete?" checkbox

    @admin.display(description="")
    def delete_button(self, question):
        if not question.pk:
            return ""
        url = reverse("admin:posts_question_delete", args=[question.pk])
        return format_html('<a class="deletelink" href="{}">Delete this question</a>', url)

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="Choices")
    def choices_summary(self, question):
        choices = list(question.choices.all())
        if not choices:
            return "No choices yet: open “Change” to add them (hidden from readers until then)."
        if question.kind == Question.Kind.ORDER:
            return "Put in order: " + " → ".join(c.text for c in choices)
        prefix = "Scenario: " if question.kind == Question.Kind.SCENARIO else ""
        return prefix + " / ".join(("✔ " if c.is_correct else "") + c.text for c in choices)


@admin.register(Post)
class PostAdmin(TranslateAdminMixin, AnyLanguageAdminMixin, TranslationAdmin):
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

    translate_success_hint = " Use the preview links before publishing."

    def get_urls(self):
        preview = path("markdown-preview/", self.admin_site.admin_view(self.markdown_preview),
                       name="posts_post_markdown_preview")
        return [preview, *super().get_urls()]

    def markdown_preview(self, request):
        """The body editor's preview pane: the same renderer and sanitizer as the site."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not self.has_change_permission(request) and not self.has_add_permission(request):
            raise PermissionDenied
        return JsonResponse({"html": render_markdown(request.POST.get("text", ""))})

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = dict(extra_context or {})
        post = self.get_object(request, object_id)
        if post is not None:
            extra_context["share_url"] = share_url(post)
            extra_context["preview_langs"] = settings.LANGUAGES
            if request.method == "GET":
                self._warn_incomplete_questions(request, post)
        return super().change_view(request, object_id, form_url, extra_context)

    def _warn_incomplete_questions(self, request, post):
        incomplete = [
            q.text for q in post.questions.prefetch_related("choices")
            if not question_is_answerable(q)
        ]
        if incomplete:
            messages.warning(
                request,
                "Some questions have no valid choices yet and are hidden from the post: "
                + ", ".join(incomplete)
                + ". Open each question's \"Change\" link to add choices.",
            )


@admin.register(Notice)
class NoticeAdmin(TranslateAdminMixin, AnyLanguageAdminMixin, TranslationAdmin):
    """The notice board popup. Every current notice is listed in it, newest first."""
    form = NoticeForm
    list_display = ("title", "style", "is_active", "starts_at", "ends_at", "shown_now", "updated_at")
    list_editable = ("is_active",)
    fields = ("title", "style", "body", "button_label", "button_url", "is_active", "starts_at", "ends_at")
    radio_fields = {"style": admin.VERTICAL}

    @admin.display(boolean=True, description="Shown now")
    def shown_now(self, notice):
        return Notice.objects.current().filter(pk=notice.pk).exists()
