from edge_tts.web import build_legado_config


def test_legado_config_uses_http_tts_schema() -> None:
    config = build_legado_config(
        "https://tts.example.com",
        "Edge TTS - Xiaoxiao",
        "zh-CN-XiaoxiaoNeural",
        0,
        100,
    )

    assert len(config) == 1
    source = config[0]
    assert source["name"] == "Edge TTS - Xiaoxiao"
    assert source["contentType"] == "audio/mpeg"
    assert source["url"].startswith("https://tts.example.com/api/tts?")
    assert "text={{java.encodeURI(java.encodeURI(speakText))}}" in source["url"]
    assert "rate={{String((speakSpeed - 5) * 2)}}" in source["url"]
    assert "voice=zh-CN-XiaoxiaoNeural" in source["url"]
    assert source["id"] < 0
    assert source["concurrentRate"] == "2"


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
