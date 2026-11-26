"""Which model fields get per-language columns (django-modeltranslation)."""

from modeltranslation.translator import TranslationOptions, register

from posts.models import Audience, Category, Choice, Post, Question


@register(Category)
class CategoryTR(TranslationOptions):
    fields = ("name",)


@register(Audience)
class AudienceTR(TranslationOptions):
    fields = ("name", "tagline")


@register(Post)
class PostTR(TranslationOptions):
    fields = ("title", "summary", "body")


@register(Question)
class QuestionTR(TranslationOptions):
    fields = ("text", "explanation")


@register(Choice)
class ChoiceTR(TranslationOptions):
    fields = ("text", "reaction")
