import json

import pytest

from edge_tts.web import _parse_int, _tts_rate, build_legado_config


def test_legado_config_uses_http_tts_post_form_schema() -> None:
    config = build_legado_config(
        "https://tts.example.com",
        "Edge 晓晓（女声·自然）",
        "zh-CN-XiaoxiaoNeural",
        0,
        0,
    )

    assert len(config) == 1
    source = config[0]
    assert source["name"] == "Edge 晓晓（女声·自然）"
    assert source["id"] < 0

    endpoint, request_json = source["url"].split(",", 1)
    assert endpoint == "https://tts.example.com/api/tts"
    request = json.loads(request_json)
    assert request["method"] == "POST"
    assert request["headers"] == {
        "Content-Type": "application/x-www-form-urlencoded"
    }
    assert request["body"] == (
        "voice=zh-CN-XiaoxiaoNeural"
        "&pitch=%2B0Hz"
        "&volume=%2B0%25"
        "&speed={{speakSpeed}}"
        "&text={{encodeURIComponent(speakText)}}"
    )
    assert "java.encodeURI" not in source["url"]


def test_legado_config_url_encodes_voice_and_units() -> None:
    source = build_legado_config(
        "http://10.20.99.8:1233/",
        "Edge TTS",
        "voice/name test",
        -5,
        150,
    )[0]
    endpoint, request_json = source["url"].split(",", 1)
    request = json.loads(request_json)

    assert endpoint == "http://10.20.99.8:1233/api/tts"
    assert request["body"] == (
        "voice=voice%2Fname%20test"
        "&pitch=%2B150Hz"
        "&volume=-5%25"
        "&speed={{speakSpeed}}"
        "&text={{encodeURIComponent(speakText)}}"
    )


def test_legado_speed_maps_to_edge_tts_rate() -> None:
    assert _tts_rate({"speed": "5"}) == 0
    assert _tts_rate({"speed": "50"}) == 90
    assert _tts_rate({"rate": "25"}) == 25


def test_form_parameter_units_are_accepted() -> None:
    assert _parse_int({"volume": "+0%"}, "volume", 0, -100, 100, suffix="%") == 0
    assert _parse_int({"pitch": "+150Hz"}, "pitch", 0, -1000, 1000, suffix="Hz") == 150


def test_invalid_legado_speed_is_rejected() -> None:
    with pytest.raises(ValueError):
        _tts_rate({"speed": "4"})


def test_legado_config_has_stable_id_for_same_engine() -> None:
    first = build_legado_config(
        "https://tts.example.com",
        "Edge TTS",
        "zh-CN-XiaoxiaoNeural",
        0,
        0,
    )[0]
    second = build_legado_config(
        "https://tts.example.com",
        "Edge TTS renamed",
        "zh-CN-XiaoxiaoNeural",
        0,
        0,
    )[0]

    assert first["id"] == second["id"]
