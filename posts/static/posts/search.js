// Client-side search: works on a static host. Reads ?q=, loads the JSON
// index of published posts and renders matching cards.
(function () {
  "use strict";

  function el(tag, className, text) {
    var n = document.createElement(tag);
    if (className) n.className = className;
    if (text != null) n.textContent = text;
    return n;
  }

  function card(post, siteName, i) {
    var li = el("li");
    li.style.setProperty("--i", i);
    var a = el("a", "card");
    a.href = post.url;
    if (post.cover) {
      var img = el("img", "card-cover");
      img.src = post.cover; img.alt = ""; img.loading = "lazy";
      a.appendChild(img);
    } else {
      var empty = el("div", "card-cover is-empty");
      empty.setAttribute("aria-hidden", "true");
      empty.appendChild(el("span", null, siteName));
      a.appendChild(empty);
    }
    var body = el("div", "card-body");
    var meta = el("p", "card-meta");
    meta.appendChild(el("span", "card-category", post.category));
    meta.appendChild(el("time", null, post.date));
    body.appendChild(meta);
    if (post.audiences.length) {
      var tags = el("p", "audience-tags");
      post.audiences.forEach(function (name) { tags.appendChild(el("span", "audience-tag", name)); });
      body.appendChild(tags);
    }
    body.appendChild(el("h2", "card-title", post.title));
    body.appendChild(el("p", "card-summary", post.summary));
    a.appendChild(body);
    li.appendChild(a);
    return li;
  }

  function init() {
    var list = document.querySelector("[data-search-results]");
    var summary = document.querySelector("[data-search-summary]");
    if (!list) return;
    var q = (new URLSearchParams(location.search).get("q") || "").trim();
    var input = document.querySelector(".search-input");
    if (input) input.value = q;
    if (!q) { summary.textContent = siteT("search_empty_query"); return; }

    var needle = q.toLowerCase();
    fetch(list.dataset.indexUrl)
      .then(function (r) { return r.json(); })
      .then(function (posts) {
        var hits = posts.filter(function (p) {
          return (p.title + "\n" + p.summary + "\n" + p.text).toLowerCase().indexOf(needle) !== -1;
        });
        if (!hits.length) {
          summary.textContent = siteT("search_no_hits", {q: q});
          return;
        }
        summary.textContent = siteT("search_hits", {q: q, n: hits.length});
        hits.forEach(function (p, i) { list.appendChild(card(p, list.dataset.siteName, Math.min(i, 8))); });
      })
      .catch(function () { summary.textContent = siteT("search_load_failed"); });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
