from django.urls import path

from posts import views

app_name = "posts"

# <str:slug> rather than <slug:slug>: the slug converter is ASCII-only,
# but Post.slug allows Japanese.
urlpatterns = [
    path("", views.home, name="home"),
    path("blog/", views.post_list, name="list"),
    path("blog/c/<slug:slug>/", views.category_list, name="category"),
    path("blog/c/<slug:slug>/page/<int:page>/", views.category_list, name="category_page"),
    path("for/<slug:slug>/", views.audience_list, name="audience"),
    path("for/<slug:slug>/page/<int:page>/", views.audience_list, name="audience_page"),
    path("for/<slug:slug>/c/<slug:category_slug>/", views.audience_list, name="audience_category"),
    path("for/<slug:slug>/c/<slug:category_slug>/page/<int:page>/", views.audience_list,
         name="audience_category_page"),
    path("search/", views.search, name="search"),
    path("search-index.json", views.search_index, name="search_index"),
    path("about/", views.about, name="about"),
    path("support/", views.support, name="support"),
    path("notices/", views.notices, name="notices"),
    path("p/<str:slug>/", views.post_detail, name="detail"),
    path("p/<str:slug>/qr.png", views.post_qr, name="qr"),
]
