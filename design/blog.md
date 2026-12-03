# Telegram blog

The owner's public channel `https://t.me/tsarev_startup` is the source. The site has a blog menu entry, a home-page preview, full static article pages, topic archives, text search, pagination, and an RSS feed.

## Refreshing

The existing deploy workflow also runs hourly, at minute 17 UTC. GitHub may delay scheduled jobs. It reads new/edited public messages, revisits an older window, classifies changed texts, rebuilds static pages, validates links, commits the archive and generated pages, and requests a GitHub Pages build. All work happens on a standard Ubuntu runner in this public repository; no subscription widget, paid inference endpoint, Telegram token or bot is used.

Original text, sanitized formatting, dates, original links, forwarding attribution, and available photos are kept under `content/telegram/YYYY-MM.json`. Editorial metadata lives in a separate `editorial` object. Photo thumbnails are copied to `site/assets/blog/`; large videos, files, polls and other attachments retain a link to the original Telegram post. Public media unavailable in Telegram's web preview can be opened at the source.

Source access uses the public Telegram web preview rather than an official archive API. If its HTML changes or Telegram is temporarily unavailable, the last successfully saved archive remains on the website. The job emits a warning instead of replacing the archive with an empty result. Deletions are applied after two successful covered checks. Historic windows rotate, so old edits/deletions can take longer to appear than a new post. A daily checked date keeps the repository active during quiet periods.

## Automatic topics

`scripts/blog_tags.py` uses the Apache-2.0 multilingual MiniLM model through FastEmbed/ONNX locally on the runner. There are no paid model calls or API keys. Text vectors are normalized before cosine comparison with topic descriptions; explicit title cues disambiguate short headlines. Existing decisions are reused until the text or classification version changes. A lightweight local keyword fallback keeps new posts classified if model downloads fail; such fallback decisions are retried later.

The taxonomy and its descriptions are in `content/blog-topics.json`. Recent posts were also reviewed editorially in `content/blog-curation.json`; each override is tied to the exact text fingerprint, so an edited post is classified afresh. The owner does not need to add hashtags or repeat publications on the website. Automatic labels can still be corrected in those small configuration files.

The topic labels describe the imported content; the source posts are not rewritten. Bold and italic emphasis use additional faces of the same Athelas family. The site's two families remain Neocyr and Athelas.

## Local commands

```text
python -m pip install -r requirements-blog.txt
python scripts/sync_blog.py
python scripts/build_blog.py
python -m unittest discover -s scripts -p 'test_*.py'
python scripts/check_site.py --assets
python scripts/check_seo.py
```

Use `python scripts/sync_blog.py --backfill` for a complete public archive scan, or `--retag` to recompute topics. `--offline-tags` selects the non-model fallback for an offline development check. The full model is cached under `.cache/blog-model`, outside the published site and Git history.

The final build stage calls `scripts/seo_site.py`: canonical metadata comes from CNAME, author identity links to `/about/`, archive pagination has distinct metadata, and pages containing only external attachments are noindex but remain accessible. Source post bodies are not rewritten. The generated sitemap includes all indexable HTML pages. This stage also creates the owner profile and mentoring page from the reviewed content in the script and `content/seo.json`; it does not invent prices, reviews or edit dates.

References:
- https://docs.github.com/en/billing/concepts/product-billing/github-actions
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- https://docs.github.com/en/rest/pages/pages#request-a-github-pages-build
- https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
- https://qdrant.github.io/fastembed/Getting%20Started/
