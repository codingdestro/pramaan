from datetime import UTC, datetime
from pathlib import Path

from pramaan.data.providers.news import NewsRssProvider

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
FIXTURE = (Path(__file__).parent / "fixtures" / "news" / "feed.xml").read_text()


def test_fetch_keeps_only_past_items_and_strips_html():
    provider = NewsRssProvider(["https://feed.test"], fetcher=lambda url: FIXTURE)

    result = provider.fetch("DEMO.NS", NOW)

    assert result.error is None
    assert len(result.documents) == 1
    document = result.documents[0]
    assert document.tier == "regulated_news"
    assert document.symbols == ("DEMO.NS",)
    assert document.url == "https://example.test/news/1"
    assert "<p>" not in document.text
    assert "revenue growth of 12 percent" in document.text


def test_fetch_filters_items_to_the_requested_symbol():
    feed = """<?xml version="1.0"?>
    <rss><channel>
      <item><title>Reliance Industries wins a new order</title>
        <link>https://example.test/news/reliance</link>
        <pubDate>Mon, 08 Dec 2026 09:00:00 GMT</pubDate>
        <description>Reliance said the order was large.</description></item>
      <item><title>Unrelated bank raises rates</title>
        <link>https://example.test/news/bank</link>
        <pubDate>Mon, 08 Dec 2026 09:00:00 GMT</pubDate>
        <description>A different company.</description></item>
    </channel></rss>"""
    provider = NewsRssProvider(["https://feed.test"], fetcher=lambda url: feed)

    result = provider.fetch("RELIANCE.NS", NOW)

    assert len(result.documents) == 1
    assert "Reliance" in result.documents[0].title


def test_duplicate_items_across_feeds_are_deduped():
    provider = NewsRssProvider(
        ["https://feed.one", "https://feed.two"], fetcher=lambda url: FIXTURE
    )

    result = provider.fetch("DEMO.NS", NOW)

    assert len(result.documents) == 1


def test_fetch_reports_a_feed_error_without_dropping_other_feeds():
    def fetcher(url):
        if "bad" in url:
            raise RuntimeError("down")
        return FIXTURE

    provider = NewsRssProvider(["https://bad.test", "https://good.test"], fetcher=fetcher)
    result = provider.fetch("DEMO.NS", NOW)

    assert result.error is not None
    assert "down" in result.error
    assert len(result.documents) == 1


def test_health_reports_ok():
    provider = NewsRssProvider(["https://feed.test"], fetcher=lambda url: FIXTURE)

    health = provider.health()

    assert health.ok is True
    assert health.name == "news"
    assert "2" in health.detail
