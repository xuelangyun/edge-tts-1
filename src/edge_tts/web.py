"""Small web UI and HTTP API for Edge TTS, including Legado import support."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import time
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote, urlsplit

from aiohttp import web

from .communicate import Communicate
from .voices import list_voices

LOGGER = logging.getLogger("edge_tts.web")
DEFAULT_VOICE = os.getenv("EDGE_TTS_DEFAULT_VOICE", "zh-CN-XiaoxiaoNeural")
MAX_CHARS = max(100, int(os.getenv("EDGE_TTS_MAX_CHARS", "5000")))
VOICE_CACHE_SECONDS = max(60, int(os.getenv("EDGE_TTS_VOICE_CACHE_SECONDS", "3600")))
MAX_CONCURRENT = max(1, int(os.getenv("EDGE_TTS_MAX_CONCURRENT", "4")))
PROXY = os.getenv("EDGE_TTS_PROXY") or None

INDEX_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#101722">
<title>Edge TTS 在线语音</title>
<style>
:root{color-scheme:dark;--bg:#101722;--panel:#182332;--panel2:#202e40;--line:#304157;--text:#edf3fb;--muted:#aab8ca;--accent:#75b7ff;--danger:#ff9a9a}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% 0%,#24364c 0,transparent 42%),var(--bg);color:var(--text);font:15px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
main{width:min(920px,calc(100% - 32px));margin:42px auto 64px}header{margin-bottom:24px}.eyebrow{color:var(--accent);font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase}
h1{font-size:clamp(28px,5vw,42px);line-height:1.15;margin:8px 0}header p,.hint{color:var(--muted);margin:0}
.panel{background:rgba(24,35,50,.94);border:1px solid var(--line);border-radius:18px;padding:22px;margin:16px 0;box-shadow:0 12px 32px #0002}
.section-title{font-size:17px;margin:0 0 16px}label{display:block;font-weight:650;margin:0 0 7px}
textarea,input,select{width:100%;border:1px solid var(--line);border-radius:10px;background:#111c29;color:var(--text);padding:11px 12px;font:inherit;outline:none}
textarea:focus,input:focus,select:focus{border-color:var(--accent);box-shadow:0 0 0 3px #75b7ff22}textarea{min-height:180px;resize:vertical}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.voice-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(180px,.65fr);gap:12px}
.range-row{display:grid;grid-template-columns:1fr 64px;align-items:center;gap:12px;margin:14px 0}
input[type=range]{padding:0;accent-color:var(--accent);box-shadow:none}output{color:#a5d4ff;text-align:right;font-variant-numeric:tabular-nums}
.actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}
button,.button{border:1px solid transparent;border-radius:10px;background:var(--accent);color:#0e1b29;padding:11px 16px;font:inherit;font-weight:750;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;justify-content:center;min-height:44px}
button.secondary,.button.secondary{background:var(--panel2);border-color:var(--line);color:var(--text)}button:disabled{opacity:.5;cursor:not-allowed}
.status{min-height:24px;color:var(--muted);margin-top:10px}.status.error{color:var(--danger)}audio{width:100%;margin-top:14px}
.result{display:none;margin-top:14px}.tip{border-left:3px solid var(--accent);padding:9px 12px;background:#75b7ff0c;border-radius:0 8px 8px 0;color:var(--muted);font-size:13px}
.preview{margin-top:16px;padding:16px;border:1px solid var(--line);border-radius:12px;background:#111c29}.preview[hidden]{display:none}.preview h3{font-size:16px;margin:0 0 8px}.preview pre{white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;max-height:320px;overflow:auto;padding:12px;border:1px solid var(--line);border-radius:8px;background:#0b1420;color:#dce9f8;font:12px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace}.preview .preview-block{margin-top:12px}.preview .actions{margin-top:12px}
footer{color:var(--muted);font-size:12px;text-align:center;margin-top:28px}
@media(max-width:640px){main{margin:26px auto 48px}.panel{padding:17px}.grid,.voice-grid{grid-template-columns:1fr}.actions>*{flex:1 1 100%}}
</style>
</head>
<body>
<main>
<header><div class="eyebrow">Microsoft Edge neural voices</div><h1>在线语音生成</h1><p>选择音色、调整语速和音调，在线试听并生成 MP3；也可以直接导入到「阅读」App。</p></header>
<section class="panel">
<h2 class="section-title">文本与音色</h2>
<label for="text">朗读内容</label>
<textarea id="text" maxlength="5000" placeholder="输入或粘贴需要转换成语音的文字……"></textarea>
<div class="hint"><span id="count">0</span> / 5000 字符</div>
<div class="voice-grid" style="margin-top:18px">
<div><label for="voiceSearch">搜索音色</label><input id="voiceSearch" type="search" placeholder="搜索中文、英文或音色名称"></div>
<div><label for="voice">音色</label><select id="voice"><option value="">正在加载音色…</option></select></div>
</div>
<div class="status" id="voiceStatus" role="status"></div>
</section>
<section class="panel">
<h2 class="section-title">语音参数</h2>
<div class="grid">
<div><label for="rate">语速</label><div class="range-row"><input id="rate" type="range" min="-50" max="100" step="5" value="0"><output id="rateValue">+0%</output></div></div>
<div><label for="volume">音量</label><div class="range-row"><input id="volume" type="range" min="-50" max="50" step="5" value="0"><output id="volumeValue">+0%</output></div></div>
<div><label for="pitch">音调</label><div class="range-row"><input id="pitch" type="range" min="-500" max="500" step="50" value="0"><output id="pitchValue">+0Hz</output></div></div>
</div>
<div class="actions"><button id="generate">生成并试听</button><a id="download" class="button secondary" hidden download="edge-tts.mp3">下载 MP3</a></div>
<div class="status" id="generateStatus" role="status"></div>
<div class="result" id="audioResult"><audio id="audio" controls preload="none"></audio></div>
</section>
<section class="panel">
<h2 class="section-title">导入到「阅读」App</h2>
<p class="hint">生成在线朗读引擎配置。导入后，阅读 App 会直接请求当前 Edge TTS 服务；音色由这里选择，语速继续使用阅读 App 自身的朗读速度设置。</p>
<div style="margin-top:14px"><label for="configName">引擎名称</label><input id="configName" maxlength="60" value="Edge TTS - 中文女声"></div>
<div class="actions">
<button id="import">阅读 App 一键导入</button><button id="copyImport" class="secondary">复制导入链接</button>
<a id="downloadConfig" class="button secondary" href="#" download="edge-tts-httpTTS.json">下载 JSON 配置</a>
</div>
<div class="status" id="importStatus" role="status">请确保手机可以访问本服务地址；通过反向代理部署时，建议设置 EDGE_TTS_PUBLIC_BASE_URL。</div>
<div class="tip">一键导入使用阅读 App 的 legado://import/httpTTS 协议。服务端必须能被手机访问，不能填写容器内部地址。</div>
<div id="importPreview" class="preview" hidden aria-live="polite">
<h3>导入前配置预览</h3>
<p class="hint">下面展示服务端实际生成的 JSON 配置，以及阅读 App 将打开的一键导入链接。请核对服务地址、音色和参数后再确认。</p>
<div class="preview-block"><label for="previewJson">阅读 App 实际导入的 JSON 配置</label><pre id="previewJson"></pre></div>
<div class="preview-block"><label for="previewLink">一键导入链接</label><pre id="previewLink"></pre></div>
<div class="tip">编码提示：阅读 App 使用一次 <code>encodeURIComponent(speakText)</code> 编码文本；服务端按表单规则自动解码一次，再把原文交给 Edge TTS。不要手动重复编码或替换百分号。</div>
<div class="actions"><button id="confirmImport">确认并打开阅读 App</button><button id="closePreview" class="secondary">关闭预览</button></div>
</div>
</section>
<footer>Powered by edge-tts · 声音由 Microsoft Edge 在线语音服务生成</footer>
</main>
<script>
(() => {
 const $ = (id) => document.getElementById(id);
 const textInput = $("text");
 const voiceSelect = $("voice");
 const voiceSearch = $("voiceSearch");
 let allVoices = [];
 let audioUrl = "";

 function values() {
  return {text:textInput.value,voice:voiceSelect.value,rate:Number($("rate").value),volume:Number($("volume").value),pitch:Number($("pitch").value)};
 }
 function refreshRanges() {
  const rate=Number($("rate").value), volume=Number($("volume").value), pitch=Number($("pitch").value);
  $("rateValue").textContent=(rate>0?"+":"")+rate+"%";
  $("volumeValue").textContent=(volume>0?"+":"")+volume+"%";
  $("pitchValue").textContent=(pitch>0?"+":"")+pitch+"Hz";
 }
 function renderVoices() {
  const previous=voiceSelect.value, q=voiceSearch.value.trim().toLowerCase();
  const matches=allVoices.filter(v=>[v.locale,v.short_name,v.friendly_name,v.gender].join(" ").toLowerCase().includes(q));
  voiceSelect.replaceChildren();
  for(const v of matches){const o=document.createElement("option");o.value=v.short_name;o.textContent=v.friendly_name+" · "+v.locale+" ("+v.short_name+")";voiceSelect.append(o);}
  if(matches.some(v=>v.short_name===previous))voiceSelect.value=previous;
  else if(matches.some(v=>v.short_name==="zh-CN-XiaoxiaoNeural"))voiceSelect.value="zh-CN-XiaoxiaoNeural";
  else if(matches.length)voiceSelect.selectedIndex=0;
  $("voiceStatus").textContent=matches.length?"可用音色："+matches.length:"没有匹配的音色";
  refreshConfigLinks();
 }
 async function loadVoices(){
  try{
   const r=await fetch("/api/voices"), data=await r.json();
   if(!r.ok)throw new Error(data.error||"音色列表获取失败");
   allVoices=data.voices||[];renderVoices();
  }catch(e){
   voiceSelect.innerHTML='<option value="zh-CN-XiaoxiaoNeural">zh-CN-XiaoxiaoNeural</option>';
   $("voiceStatus").textContent="在线音色列表暂不可用，可先使用默认音色。 "+e.message;
  }
 }
 function configUrl(){
  const v=values(), u=new URL("/api/legado/config.json",location.origin);
  u.searchParams.set("voice",v.voice||"zh-CN-XiaoxiaoNeural");
  u.searchParams.set("volume",String(v.volume));u.searchParams.set("pitch",String(v.pitch));
  u.searchParams.set("name",$("configName").value.trim()||"Edge TTS");
  return u.toString();
 }
 function importUrl(sourceUrl=configUrl()){return "legado://import/httpTTS?src="+encodeURIComponent(sourceUrl);}
 function refreshConfigLinks(){$("downloadConfig").href=configUrl();$("importPreview").hidden=true;}
 async function previewImport(){
  if(!voiceSelect.value){$("importStatus").textContent="请先选择音色。";$("importStatus").className="status error";return;}
  const button=$("import");button.disabled=true;
  const sourceUrl=configUrl(), link=importUrl(sourceUrl);
  try{
   const response=await fetch(sourceUrl,{cache:"no-store"});
   const body=await response.text();
   let config;
   try{config=JSON.parse(body);}catch(_){throw new Error(body||"服务端返回了无效配置");}
   if(!response.ok)throw new Error(config.error||"配置生成失败");
   if(sourceUrl!==configUrl())throw new Error("预览期间配置发生变化，请重新点击一键导入。");
   $("previewJson").textContent=JSON.stringify(config,null,2);
   $("previewLink").textContent=link;
   $("importPreview").hidden=false;
   $("importStatus").className="status";$("importStatus").textContent="配置已生成。请检查完整 JSON 和导入链接，再确认导入。";
   $("importPreview").scrollIntoView({behavior:"smooth",block:"nearest"});
  }catch(e){$("importStatus").textContent="预览失败："+e.message;$("importStatus").className="status error";}
  finally{button.disabled=false;}
 }
 async function generate(){
  const v=values();
  if(!v.text.trim()){$("generateStatus").textContent="请先输入需要朗读的文字。";$("generateStatus").className="status error";return;}
  const button=$("generate");button.disabled=true;$("generateStatus").className="status";
  $("generateStatus").textContent="正在连接 Edge TTS 并生成音频…";$("download").hidden=true;
  try{
   const r=await fetch("/api/tts",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(v)});
   if(!r.ok)throw new Error((await r.text())||"语音生成失败");
   const blob=await r.blob();if(audioUrl)URL.revokeObjectURL(audioUrl);
   audioUrl=URL.createObjectURL(blob);$("audio").src=audioUrl;$("audioResult").style.display="block";
   $("download").href=audioUrl;$("download").hidden=false;$("generateStatus").textContent="生成完成，可以试听或下载 MP3。";
  }catch(e){$("generateStatus").textContent="生成失败："+e.message;$("generateStatus").className="status error";}
  finally{button.disabled=false;}
 }
 $("text").addEventListener("input",()=>{$("count").textContent=String(textInput.value.length);});
 voiceSearch.addEventListener("input",renderVoices);
 for(const id of ["rate","volume","pitch"])$(id).addEventListener("input",refreshRanges);
 $("generate").addEventListener("click",generate);
 $("import").addEventListener("click",previewImport);
 $("confirmImport").addEventListener("click",()=>{const link=$("previewLink").textContent.trim();if(link.startsWith("legado://import/httpTTS?src="))location.assign(link);});
 $("closePreview").addEventListener("click",()=>{$("importPreview").hidden=true;});
 $("copyImport").addEventListener("click",async()=>{
  const link=importUrl();
  try{await navigator.clipboard.writeText(link);$("importStatus").textContent="已复制一键导入链接，可在手机浏览器中打开。";}
  catch(_){$("importStatus").textContent=link;}
 });
 $("configName").addEventListener("input",refreshConfigLinks);
 voiceSelect.addEventListener("change",refreshConfigLinks);
 for(const id of ["volume","pitch"])$(id).addEventListener("input",refreshConfigLinks);
 refreshRanges();refreshConfigLinks();loadVoices();
})();
</script>
</body>
</html>"""


def _parse_int(
    data: Mapping[str, Any],
    key: str,
    default: int,
    minimum: int,
    maximum: int,
    suffix: str = "",
) -> int:
    value = data.get(key, default)
    if isinstance(value, bool):
        raise ValueError(f"{key} must be an integer")
    if suffix and isinstance(value, str) and value.endswith(suffix):
        value = value[: -len(suffix)]
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{key} must be an integer") from exc
    if parsed < minimum or parsed > maximum:
        raise ValueError(f"{key} must be between {minimum} and {maximum}")
    return parsed


def _tts_rate(data: Mapping[str, Any]) -> int:
    """Read the native Legado speakSpeed (5-50) or the legacy rate value."""
    if "speed" in data:
        speak_speed = _parse_int(data, "speed", 5, 5, 50)
        return (speak_speed - 5) * 2
    return _parse_int(data, "rate", 0, -100, 200)


def _base_url(request: web.Request) -> str:
    configured = os.getenv("EDGE_TTS_PUBLIC_BASE_URL", "").strip()
    if configured:
        candidate = configured.rstrip("/")
    else:
        scheme = (
            request.headers.get("X-Forwarded-Proto", request.scheme)
            .split(",")[0]
            .strip()
        )
        host = (
            request.headers.get("X-Forwarded-Host", request.host).split(",")[0].strip()
        )
        if scheme not in {"http", "https"} or not host:
            raise ValueError("Unable to determine the public service URL")
        candidate = f"{scheme}://{host}"
    parsed = urlsplit(candidate)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("EDGE_TTS_PUBLIC_BASE_URL must be an absolute HTTP(S) URL")
    return candidate


def build_legado_config(
    base_url: str, name: str, voice: str, volume: int, pitch: int
) -> list[dict[str, Any]]:
    """Build a Legado HTTP TTS config using its POST/form request syntax."""
    body = (
        f"voice={quote(voice, safe='')}"
        f"&pitch={quote(f'{pitch:+d}Hz', safe='')}"
        f"&volume={quote(f'{volume:+d}%', safe='')}"
        "&speed={{speakSpeed}}"
        "&text={{encodeURIComponent(speakText)}}"
    )
    request_options = json.dumps(
        {
            "method": "POST",
            "headers": {"Content-Type": "application/x-www-form-urlencoded"},
            "body": body,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    stable_key = f"{base_url}|{voice}|{volume}|{pitch}"
    source_id = -(
        int.from_bytes(hashlib.sha256(stable_key.encode("utf-8")).digest()[:7], "big")
        + 1
    )
    return [
        {
            "id": source_id,
            "name": name,
            "url": f"{base_url.rstrip('/')}/api/tts,{request_options}",
        }
    ]


async def index(request: web.Request) -> web.Response:
    return web.Response(text=INDEX_HTML, content_type="text/html", charset="utf-8")


async def health(request: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def voices(request: web.Request) -> web.Response:
    now = time.monotonic()
    if now - request.app["voices_cached_at"] < VOICE_CACHE_SECONDS:
        return web.json_response({"voices": request.app["voices_cache"]})
    async with request.app["voices_lock"]:
        now = time.monotonic()
        if now - request.app["voices_cached_at"] < VOICE_CACHE_SECONDS:
            return web.json_response({"voices": request.app["voices_cache"]})
        try:
            available = await list_voices(proxy=PROXY)
            simplified = [
                {
                    "locale": item.get("Locale", ""),
                    "short_name": item.get("ShortName", ""),
                    "friendly_name": item.get(
                        "FriendlyName", item.get("ShortName", "")
                    ),
                    "gender": item.get("Gender", ""),
                }
                for item in available
                if item.get("ShortName")
            ]
            request.app["voices_cache"] = simplified
            request.app["voices_cached_at"] = time.monotonic()
            return web.json_response({"voices": simplified})
        except Exception:
            LOGGER.exception("Unable to load Edge TTS voices")
            return web.json_response(
                {"error": "无法从 Microsoft Edge TTS 获取音色列表，请检查服务器网络。"},
                status=502,
            )


async def tts(request: web.Request) -> web.StreamResponse:  # noqa: PLR0911, PLR0912
    data: dict[str, Any]
    if request.method == "POST":
        try:
            if request.content_type == "application/x-www-form-urlencoded":
                data = dict(await request.post())
            elif request.content_type == "application/json":
                json_data = await request.json()
                if not isinstance(json_data, dict):
                    return web.json_response(
                        {"error": "请求体必须是 JSON 对象"}, status=400
                    )
                data = json_data
            else:
                return web.json_response(
                    {"error": "POST 仅支持 JSON 或 application/x-www-form-urlencoded"},
                    status=415,
                )
        except (ValueError, web.HTTPException):
            return web.json_response({"error": "请求体格式无效"}, status=400)
    else:
        data = dict(request.query)

    text = data.get("text", "")
    voice = data.get("voice", DEFAULT_VOICE)
    if not isinstance(text, str) or not text.strip():
        return web.json_response({"error": "朗读文本不能为空"}, status=400)
    if len(text) > MAX_CHARS:
        return web.json_response(
            {"error": f"单次最多支持 {MAX_CHARS} 个字符"}, status=413
        )
    if not isinstance(voice, str) or not voice.strip():
        return web.json_response({"error": "voice 必须是有效的音色名称"}, status=400)

    try:
        rate = _tts_rate(data)
        volume = _parse_int(data, "volume", 0, -100, 100, suffix="%")
        pitch = _parse_int(data, "pitch", 0, -1000, 1000, suffix="Hz")
        communicate = Communicate(
            text,
            voice.strip(),
            rate=f"{rate:+d}%",
            volume=f"{volume:+d}%",
            pitch=f"{pitch:+d}Hz",
            proxy=PROXY,
        )
    except (TypeError, ValueError) as exc:
        return web.json_response({"error": str(exc)}, status=400)

    semaphore: asyncio.Semaphore = request.app["tts_semaphore"]
    try:
        await asyncio.wait_for(semaphore.acquire(), timeout=2.0)
    except asyncio.TimeoutError:
        return web.json_response(
            {"error": "当前生成任务较多，请稍后重试。"}, status=429
        )

    response = web.StreamResponse(
        headers={
            "Content-Type": "audio/mpeg",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Accel-Buffering": "no",
        }
    )
    prepared = False
    audio_received = False
    try:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                if not prepared:
                    await response.prepare(request)
                    prepared = True
                audio_received = True
                await response.write(chunk["data"])
        if not audio_received:
            if prepared:
                response.force_close()
                return response
            return web.json_response(
                {"error": "Edge TTS 未返回音频，请更换音色或稍后重试。"}, status=502
            )
        await response.write_eof()
    except (ConnectionResetError, BrokenPipeError):
        LOGGER.debug("TTS client disconnected")
    except Exception:
        LOGGER.exception("Edge TTS generation failed")
        if prepared:
            response.force_close()
        else:
            return web.json_response(
                {"error": "Edge TTS 生成失败，请稍后重试。"}, status=502
            )
    finally:
        semaphore.release()
    return response


async def legado_config(request: web.Request) -> web.Response:
    voice = request.query.get("voice", DEFAULT_VOICE)
    name = request.query.get("name", f"Edge TTS - {voice}").strip()[:60] or "Edge TTS"
    if not voice or len(voice) > 160:
        return web.json_response({"error": "voice 参数无效"}, status=400)
    try:
        volume = _parse_int(request.query, "volume", 0, -100, 100)
        pitch = _parse_int(request.query, "pitch", 0, -1000, 1000)
        config = build_legado_config(_base_url(request), name, voice, volume, pitch)
    except ValueError as exc:
        return web.json_response({"error": str(exc)}, status=400)
    return web.json_response(
        config,
        headers={"Cache-Control": "no-store"},
        dumps=lambda value: json.dumps(value, ensure_ascii=False),
    )


def create_app() -> web.Application:
    app = web.Application(client_max_size=64 * 1024)
    app["voices_cache"] = []
    app["voices_cached_at"] = 0.0
    app["voices_lock"] = asyncio.Lock()
    app["tts_semaphore"] = asyncio.Semaphore(MAX_CONCURRENT)
    app.router.add_get("/", index)
    app.router.add_get("/healthz", health)
    app.router.add_get("/api/voices", voices)
    app.router.add_route("*", "/api/tts", tts)
    app.router.add_get("/api/legado/config.json", legado_config)
    return app


def main() -> None:
    host = os.getenv("EDGE_TTS_HOST", "0.0.0.0")
    port = int(os.getenv("EDGE_TTS_PORT", "8080"))
    logging.basicConfig(
        level=os.getenv("EDGE_TTS_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    web.run_app(create_app(), host=host, port=port, access_log=None)


if __name__ == "__main__":
    main()
