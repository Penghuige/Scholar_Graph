from app.core.cache import TTLCache
from app.core.config import get_settings
from app.provider.arxiv import ArxivProvider


SAMPLE_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/1706.03762v7</id>
    <updated>2023-01-10T00:00:00Z</updated>
    <published>2017-06-12T17:57:26Z</published>
    <title> Attention Is All You Need </title>
    <summary> Transformer architecture for sequence modeling. </summary>
    <author><name>Ashish Vaswani</name></author>
    <author><name>Noam Shazeer</name></author>
    <link href="https://arxiv.org/abs/1706.03762v7" rel="alternate" type="text/html" />
    <arxiv:primary_category term="cs.CL" />
    <category term="cs.CL" />
    <category term="cs.LG" />
  </entry>
</feed>
"""


def test_parse_feed_extracts_arxiv_metadata():
    provider = ArxivProvider(settings=get_settings(), cache=TTLCache())

    entries = provider._parse_feed(SAMPLE_FEED)

    assert len(entries) == 1
    entry = entries[0]
    assert entry["display_name"] == "Attention Is All You Need"
    assert entry["publication_year"] == 2017
    assert entry["primary_topic"]["id"] == "cs.CL"
    assert len(entry["authorships"]) == 2


def test_arxiv_paper_mapping_exposes_summary_and_categories():
    provider = ArxivProvider(settings=get_settings(), cache=TTLCache())
    work = provider._parse_feed(SAMPLE_FEED)[0]

    paper = provider.paper_from_work(work)

    assert paper.abstract == "Transformer architecture for sequence modeling."
    assert paper.topics == ["cs.CL", "cs.LG"]
