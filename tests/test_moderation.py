import io
from types import SimpleNamespace

import pytest
from werkzeug.datastructures import FileStorage

import moderation
from moderation import ModerationDecision, ModerationUnavailable, moderate_artwork


def upload(data=b"image-bytes"):
    return FileStorage(stream=io.BytesIO(data), filename="art.jpg", content_type="image/jpeg")


def test_disabled_moderation_allows_without_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    decision = moderate_artwork(upload(), "Title", "Description", enabled=False)
    assert decision == ModerationDecision(allowed=True)


def test_enabled_moderation_fails_closed_without_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ModerationUnavailable):
        moderate_artwork(upload(), "Title", "Description")


def test_moderation_blocks_flagged_category_and_rewinds_stream(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    result = SimpleNamespace(categories=SimpleNamespace(sexual=True),
                             category_scores=SimpleNamespace(sexual=0.91))
    fake_client = SimpleNamespace(moderations=SimpleNamespace(create=lambda **kwargs:
                                  SimpleNamespace(results=[result])))
    monkeypatch.setattr(moderation, "OpenAI", lambda **kwargs: fake_client)
    image = upload()
    decision = moderate_artwork(image, "Title", "Description")
    assert decision.allowed is False
    assert decision.reason == "sexual_content"
    assert image.stream.tell() == 0


def test_moderation_blocks_score_at_custom_threshold(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    result = SimpleNamespace(categories=SimpleNamespace(sexual=False),
                             category_scores=SimpleNamespace(sexual=0.30))
    fake_client = SimpleNamespace(moderations=SimpleNamespace(create=lambda **kwargs:
                                  SimpleNamespace(results=[result])))
    monkeypatch.setattr(moderation, "OpenAI", lambda **kwargs: fake_client)
    assert moderate_artwork(upload(), "Title", "Description", threshold=0.25).allowed is False


def test_moderation_allows_low_score(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    result = SimpleNamespace(categories=SimpleNamespace(sexual=False),
                             category_scores=SimpleNamespace(sexual=0.01))
    fake_client = SimpleNamespace(moderations=SimpleNamespace(create=lambda **kwargs:
                                  SimpleNamespace(results=[result])))
    monkeypatch.setattr(moderation, "OpenAI", lambda **kwargs: fake_client)
    assert moderate_artwork(upload(), "Title", "Description").allowed is True


def test_text_only_moderation_omits_image_input(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    captured = {}
    result = SimpleNamespace(categories=SimpleNamespace(sexual=False),
                             category_scores=SimpleNamespace(sexual=0.01))

    def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(results=[result])

    fake_client = SimpleNamespace(moderations=SimpleNamespace(create=create))
    monkeypatch.setattr(moderation, "OpenAI", lambda **kwargs: fake_client)
    assert moderate_artwork(None, "Title", "Description").allowed is True
    assert captured["input"] == [
        {"type": "text", "text": "Artwork title: Title\nDescription: Description"}
    ]
