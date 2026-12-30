"""作成者の SNS のリンク：見分け・1 人 1 つ・保存・レポートへの写し。"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "organizer"))
import creator_sns as sns


@pytest.mark.parametrize("text, service, url", [
    ("https://x.com/Some_One", "x", "https://x.com/Some_One"),
    ("https://twitter.com/Some_One/status/123?s=20", "x", "https://x.com/Some_One"),
    ("x.com/@Some_One/", "x", "https://x.com/Some_One"),
    ("@Some_One", "x", "https://x.com/Some_One"),
    ("https://bsky.app/profile/Some.bsky.social/post/abc", "bluesky", "https://bsky.app/profile/some.bsky.social"),
    ("@some.bsky.social", "bluesky", "https://bsky.app/profile/some.bsky.social"),
    ("https://bsky.app/profile/did:plc:abc123", "bluesky", "https://bsky.app/profile/did:plc:abc123"),
    ("https://www.pixiv.net/users/123?lang=ja#top", "link", "https://www.pixiv.net/users/123?lang=ja#top"),
    ("example.com/作者", "link", "https://example.com/%E4%BD%9C%E8%80%85"),
    ("example.com", "link", "https://example.com/"),
    ("http://例え.jp:8080/a", "link", "http://xn--r8jz45g.jp:8080/a"),
    ("https://x.com/home", "link", "https://x.com/home"),
    ("https://x.com.example.com/a", "link", "https://x.com.example.com/a"),
    ("https://example.com/a\"><b>'", "link", "https://example.com/a%22%3E%3Cb%3E%27"),
])
def test_service_is_recognised(text, service, url):
    link = sns.parse(text)
    assert (link["service"], link["url"]) == (service, url)


@pytest.mark.parametrize("text", ["", None, "someone", "javascript:alert(1)", "javascript://x.com/%0aalert(1)", "data:text/html,a", "https://x.com@example.com/a", "a@example.com",
                                  "https://bsky.app/profile/a<b", "file:///c:/a", "http://[", "https://localhost/a", "https://example.com:99999/", "https://a b.com/"])
def test_other_text_is_refused(text):
    assert sns.parse(text) is None


def test_one_link_for_one_person(tmp_path):
    groups = [["旧名", "新しい名前"]]
    links = sns.register("旧名", "@old", {}, groups)
    links = sns.register("新しい名前", "new.bsky.social", links, groups)
    assert list(links) == ["新しい名前"] and sns.find("旧名", links, groups)["service"] == "bluesky"
    path = tmp_path / "a" / sns.FILE_NAME
    sns.save(links, path)
    assert sns.load(path) == links and json.loads(path.read_text(encoding="utf-8"))["version"] == 1
    assert sns.register("旧名", "", links, groups) == {}
    with pytest.raises(ValueError):
        sns.register("旧名", "文字だけ", links, groups)


def test_shown_name_tells_the_real_place():
    assert sns.parse("https://www.example.com/")["handle"] == "example.com"
    assert sns.parse("https://x.com.example.com/a")["handle"].startswith("x.com.example.com")
    assert len(sns.parse("https://example.com/" + "a" * 200)["handle"]) == 48


def test_newer_or_broken_file_is_kept(tmp_path):
    path = tmp_path / sns.FILE_NAME
    for text in ('{"version": 2, "links": {}}', "{broken"):
        path.write_text(text, encoding="utf-8")
        assert sns.load(path) == {}
        with pytest.raises(ValueError):
            sns.save({}, path)
        assert path.read_text(encoding="utf-8") == text


def test_report_file_cannot_close_the_script(tmp_path):
    sns.write_report_file(tmp_path, {"</script><b>": sns.parse("@a")})
    text = (tmp_path / sns.REPORT_FILE_NAME).read_text(encoding="utf-8")
    assert "</script" not in text and text.startswith("window.LO4FH6_CREATOR_SNS = ")
