# edge-tts

`edge-tts` lets you use Microsoft Edge's online text-to-speech service from Python, from the command line, or through the included web service.

## Web interface

The web service provides:

- Online text-to-speech generation, audio preview and MP3 download.
- Searchable Microsoft Edge neural voice list.
- A Legado / 「阅读」App HTTP TTS configuration generator.
- One-tap import through `legado://import/httpTTS?src=...`.

Run locally:

~~~bash
uv sync
uv run edge-tts-web
~~~

Open `http://localhost:8080` in a browser.

### Import into 阅读 (Legado)

1. Open the web page from an address that is reachable by the Android device.
2. Enter text to preview audio, select a voice, and adjust volume/pitch.
3. Tap **阅读 App 一键导入** on the Android device.
4. Confirm the new HTTP TTS engine in 阅读.

The exported configuration follows 阅读's HTTP TTS POST format and sends `application/x-www-form-urlencoded` fields. Text is encoded once with `encodeURIComponent(speakText)` and decoded by the form parser on the server. The selected voice, volume and pitch are included in the form body. 阅读's native `speakSpeed` value (5–50) is mapped to Edge TTS rate (0–90%).

When deploying behind a reverse proxy or using a public domain, set `EDGE_TTS_PUBLIC_BASE_URL` to the externally reachable base URL. For example:

~~~bash
EDGE_TTS_PUBLIC_BASE_URL=https://tts.example.com
~~~

Without this setting, the service derives the URL from the incoming request host and forwarded-proto headers. The phone must be able to reach that address; a Docker-internal hostname or `localhost` on the server will not work from a phone.

### Docker

After this change is merged, GitHub Actions builds multi-architecture images for `linux/amd64` and `linux/arm64`, then publishes them to Huawei Cloud SWR when code is pushed to `master` or a version tag (`v*`) is pushed.

Image repository:

~~~text
swr.cn-east-3.myhuaweicloud.com/galbot/edge-tts
~~~

The `master` branch publishes the `latest` and `master` tags. Version tags such as `v1.2.3` publish `1.2.3` and `1.2` tags. The workflow authenticates with the GitHub Actions secrets `HUAWEICLOUD_ACCESS_KEY` and `HUAWEICLOUD_SECRET_KEY`.

Before pulling a private SWR image, log in to the registry using the Docker login command provided by the Huawei Cloud SWR console. Start with Docker Compose:

~~~bash
docker compose pull
docker compose up -d
~~~

Or run the image directly:

~~~bash
docker run -d \
  --name edge-tts \
  --restart unless-stopped \
  -p 8080:8080 \
  -e EDGE_TTS_PUBLIC_BASE_URL=https://tts.example.com \
  swr.cn-east-3.myhuaweicloud.com/galbot/edge-tts:latest
~~~

Useful environment variables:

| Variable | Default | Description |
| --- | --- | --- |
| `EDGE_TTS_HOST` | `0.0.0.0` | Listen address |
| `EDGE_TTS_PORT` | `8080` | Listen port inside the container |
| `EDGE_TTS_PUBLIC_BASE_URL` | Auto-detected | Public URL used in generated 阅读 configuration |
| `EDGE_TTS_DEFAULT_VOICE` | `zh-CN-XiaoxiaoNeural` | Initial voice |
| `EDGE_TTS_MAX_CHARS` | `5000` | Maximum characters per request |
| `EDGE_TTS_MAX_CONCURRENT` | `4` | Maximum concurrent synthesis requests |
| `EDGE_TTS_VOICE_CACHE_SECONDS` | `3600` | Voice-list cache lifetime |
| `EDGE_TTS_PROXY` | Empty | Optional outbound proxy for Microsoft Edge requests |

The service uses Microsoft's online Edge TTS endpoint; the container does not include a local speech model or require a GPU. Protect public deployments with an HTTPS reverse proxy and suitable access/rate limits.

## Installation

    $ uv add edge-tts          # or: pip install edge-tts

To use only the commands, install them as a tool, or run them without installing:

    $ uv tool install edge-tts
    $ uvx edge-tts --text "Hello, world!" --write-media hello.mp3

## Command line

    $ edge-tts --text "Hello, world!" --write-media hello.mp3 --write-subtitles hello.srt

To play the speech back immediately, use `edge-playback`, which takes the same options except `--write-media`, `--write-subtitles` and `--list-voices`. It requires [mpv](https://mpv.io/), except on Windows.

    $ edge-playback --text "Hello, world!"

List the available voices with `--list-voices`, and pick one with `--voice`:

    $ edge-tts --voice ar-EG-SalmaNeural --text "مرحبا كيف حالك؟" --write-media hello.mp3

Adjust the speech with `--rate`, `--volume` and `--pitch`. Write negative values with `=`, so they aren't read as options:

    $ edge-tts --rate=-50% --pitch=-5Hz --text "Hello, world!" --write-media hello.mp3

Run `edge-tts --help` for all options. Custom SSML isn't supported, because the service only accepts the SSML that Microsoft Edge itself generates.

## Python

~~~python
import edge_tts

edge_tts.Communicate("Hello, world!", "en-GB-SoniaNeural").save_sync("hello.mp3")
~~~

See [examples/](/examples/) for async usage, streaming, subtitles and voice selection.

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common errors, such as `NoAudioReceived`, and how to deal with them.

## Development

~~~bash
uv sync
uv run pre-commit install
uv run pytest
~~~

Releases are published to PyPI automatically when a GitHub release is created.
