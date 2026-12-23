"""翻译引擎层。

默认使用本地离线模型（Helsinki opus-mt 的 CTranslate2 int8 版本），
不访问任何第三方服务；在线引擎（必应网页 / MyMemory / DeepL / OpenAI 兼容）
仅作为用户在设置里主动选择的备选项。

对外接口：
    mgr = TranslatorManager(config)
    text, provider_label = mgr.translate("今天天气不错", "zh2en" | "en2zh" | "auto")
"""
from __future__ import annotations

import html
import os
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

MODEL_PAIRS = {"zh2en": "opus-mt-zh-en", "en2zh": "opus-mt-en-zh"}

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_ASCII_ALPHA_RE = re.compile(r"[A-Za-z]")


class TranslateError(Exception):
    """翻译失败（信息可直接展示给用户）。"""


def resolve_direction(text: str, direction: str) -> str:
    """把 zh2en/en2zh/auto 解析成实际的 zh2en 或 en2zh。"""
    if direction in ("zh2en", "en2zh"):
        return direction
    cjk = len(_CJK_RE.findall(text))
    latin = len(_ASCII_ALPHA_RE.findall(text))
    # 只要含中文且中文字数不太吃亏，就按中→英处理；纯英文按英→中
    if cjk > 0 and cjk * 2 >= latin:
        return "zh2en"
    return "en2zh"


# ---------------------------------------------------------------------------
# 本地离线模型
# ---------------------------------------------------------------------------
class LocalCT2Provider:
    label = "本地离线模型"
    name = "local"

    def __init__(self, models_dir) -> None:
        self.models_dir = str(models_dir)
        self._loaded: dict[str, tuple[Any, Any, Any]] = {}
        self._lock = threading.Lock()

    def available(self, direction: str) -> bool:
        d = os.path.join(self.models_dir, MODEL_PAIRS[direction])
        return all(
            os.path.isfile(os.path.join(d, f))
            for f in ("model.bin", "source.spm", "target.spm")
        )

    def _ensure(self, direction: str):
        if direction in self._loaded:
            return self._loaded[direction]
        with self._lock:
            if direction in self._loaded:
                return self._loaded[direction]
            if not self.available(direction):
                raise TranslateError(
                    f"本地翻译模型缺失：models/{MODEL_PAIRS[direction]}"
                )
            try:
                import ctranslate2
                import sentencepiece as spm
            except Exception as exc:  # pragma: no cover
                raise TranslateError(f"离线翻译组件加载失败：{exc}") from exc
            d = os.path.join(self.models_dir, MODEL_PAIRS[direction])
            try:
                threads = max(1, min(8, os.cpu_count() or 4))
                translator = ctranslate2.Translator(
                    d,
                    device="cpu",
                    compute_type="int8",
                    intra_threads=threads,
                    inter_threads=1,
                )
                # SentencePiece 的 C++ 加载不支持中文路径，改为读取字节流加载
                src_spm = spm.SentencePieceProcessor(
                    model_proto=Path(os.path.join(d, "source.spm")).read_bytes()
                )
                tgt_spm = spm.SentencePieceProcessor(
                    model_proto=Path(os.path.join(d, "target.spm")).read_bytes()
                )
            except Exception as exc:
                raise TranslateError(
                    f"本地翻译模型加载失败（{MODEL_PAIRS[direction]}）：{exc}"
                ) from exc
            self._loaded[direction] = (translator, src_spm, tgt_spm)
            return self._loaded[direction]

    def warmup(self, directions=("zh2en", "en2zh")) -> None:
        for d in directions:
            try:
                self._ensure(d)
            except TranslateError:
                pass

    def _run(self, direction: str, line: str) -> str:
        translator, src_spm, tgt_spm = self._ensure(direction)
        src_tokens = src_spm.encode(line, out_type=str)
        if not src_tokens:
            return line
        if len(src_tokens) > 400:
            src_tokens = src_tokens[:400]
        batch = [src_tokens + ["</s>"]]
        try:
            results = translator.translate_batch(
                batch,
                beam_size=4,
                max_decoding_length=256,
                repetition_penalty=1.05,
            )
        except Exception as exc:
            raise TranslateError(f"离线翻译推理失败：{exc}") from exc
        hyp = results[0].hypotheses[0] if results and results[0].hypotheses else []
        out = tgt_spm.decode(hyp).strip()
        return out or line

    @staticmethod
    def _dedupe_key(s: str) -> str:
        return re.sub(r"[\W_]+", "", s.lower(), flags=re.UNICODE)

    def translate(self, text: str, direction: str) -> str:
        raw = [ln.strip() for ln in str(text).split("\n") if ln.strip()]
        if not raw:
            return ""

        def needs(line: str) -> bool:
            if direction == "zh2en":
                return bool(_CJK_RE.search(line))
            return bool(_ASCII_ALPHA_RE.search(line))

        results: list[str] = [""] * len(raw)
        # 已经是目标语言的行先保留（双语字幕时优先保留原句，如中文行）
        for i, line in enumerate(raw):
            if not needs(line):
                results[i] = line
        for i, line in enumerate(raw):
            if results[i]:
                continue
            out = self._run(direction, line).strip()
            if direction == "en2zh":
                # opus-mt 英译中会在中文分句之间留下空格，去掉更自然
                out = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", out)
                out = re.sub(r"\s+([，。！？；：、])", r"\1", out)
            results[i] = out

        # 去重：未翻译的原句优先保留，译文与之重复时只留一份
        seen: set[str] = set()
        kept = [False] * len(raw)
        for i, line in enumerate(raw):
            if not needs(line) and results[i]:
                key = self._dedupe_key(results[i])
                if key and key not in seen:
                    seen.add(key)
                    kept[i] = True
        for i, line in enumerate(raw):
            if needs(line) and results[i]:
                key = self._dedupe_key(results[i])
                if key and key not in seen:
                    seen.add(key)
                    kept[i] = True
        return "\n".join(results[i] for i in range(len(raw)) if kept[i])

    def close(self) -> None:
        self._loaded.clear()


# ---------------------------------------------------------------------------
# 在线引擎（可选）
# ---------------------------------------------------------------------------
class BingWebProvider:
    """必应网页翻译公开接口（免 Key）。仅在用户选择“在线翻译”时使用。"""

    name = "bing"
    label = "必应翻译"
    _PAGE = "https://cn.bing.com/translator"
    _API = "https://cn.bing.com/ttranslatev3"

    def __init__(self) -> None:
        import requests

        self._requests = requests
        self._session = requests.Session()
        self._session.headers.update(
            {
                "User-Agent": _USER_AGENT,
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            }
        )
        self._token: tuple[str, str, str, str, float] | None = None
        self._counter = 0

    def _refresh_token(self) -> None:
        try:
            resp = self._session.get(self._PAGE, timeout=8)
            body = resp.text
        except Exception as exc:
            raise TranslateError(f"必应翻译页面连接失败：{exc}") from exc
        m_ig = re.search(r'IG:"([A-F0-9]+)"', body)
        m_iid = re.search(r'data-iid="(translator\.\d+)"', body)
        m_tok = re.search(
            r'params_AbusePreventionHelper\s*=\s*\[(\d+),"([^"]+)",(\d+)\]', body
        )
        if not (m_ig and m_iid and m_tok):
            raise TranslateError("必应翻译页面结构变化，暂时无法使用")
        self._token = (
            m_ig.group(1),
            m_iid.group(1),
            m_tok.group(1),
            m_tok.group(2),
            time.time(),
        )

    def translate(self, text: str, direction: str) -> str:
        # direction=zh2en 表示中译英 → from=zh-Hans, to=en；en2zh 反之
        if direction == "zh2en":
            from_lang, to_lang = "zh-Hans", "en"
        else:
            from_lang, to_lang = "en", "zh-Hans"
        last_err: Exception | None = None
        for _ in range(2):
            if self._token is None or time.time() - self._token[4] > 240:
                self._refresh_token()
            ig, iid, key, token, _ = self._token  # type: ignore[misc]
            self._counter += 1
            try:
                resp = self._session.post(
                    self._API,
                    params={"isVertical": "1", "IG": ig, "IID": f"{iid}.{self._counter}"},
                    data={
                        "fromLang": from_lang,
                        "to": to_lang,
                        "text": str(text),
                        "token": token,
                        "key": key,
                    },
                    headers={
                        "Referer": self._PAGE,
                        "Origin": "https://cn.bing.com",
                    },
                    timeout=10,
                )
                data = resp.json()
                if isinstance(data, list) and data:
                    out = data[0]["translations"][0]["text"]
                    if out:
                        return str(out).strip()
                last_err = TranslateError(f"必应翻译返回异常：{str(data)[:80]}")
            except TranslateError:
                raise
            except Exception as exc:
                last_err = TranslateError(f"必应翻译请求失败：{exc}")
            # 令牌可能失效，刷新后再试一次
            self._token = None
        raise last_err or TranslateError("必应翻译失败")

    def close(self) -> None:
        try:
            self._session.close()
        except Exception:
            pass


class MyMemoryProvider:
    name = "mymemory"
    label = "MyMemory"

    def __init__(self) -> None:
        import requests

        self._requests = requests

    def translate(self, text: str, direction: str) -> str:
        pair = "zh-CN|en" if direction == "zh2en" else "en|zh-CN"
        try:
            resp = self._requests.get(
                "https://api.mymemory.translated.net/get",
                params={"q": str(text), "langpair": pair},
                headers={"User-Agent": _USER_AGENT},
                timeout=10,
            )
            data = resp.json()
        except Exception as exc:
            raise TranslateError(f"MyMemory 请求失败：{exc}") from exc
        status = str(data.get("responseStatus", ""))
        translated = str((data.get("responseData") or {}).get("translatedText") or "").strip()
        if status != "200" or not translated:
            detail = str(data.get("responseDetails") or "").strip()
            raise TranslateError(f"MyMemory 返回异常（{status}）：{detail[:60]}")
        if "MYMEMORY WARNING" in translated.upper() or data.get("quotaFinished"):
            raise TranslateError("MyMemory 今日免费额度已用完")
        return html.unescape(translated)


class ChainProvider:
    """按顺序尝试多个在线引擎，记住最近可用的那个，失败引擎冷却 45 秒。"""

    name = "online_chain"

    def __init__(self, providers: list[Any]) -> None:
        self.providers = providers
        self._cooldown: dict[str, float] = {}
        self.last_label = ""
        self.label = " + ".join(p.label for p in providers)

    def translate(self, text: str, direction: str) -> str:
        now = time.time()
        ready = [p for p in self.providers if self._cooldown.get(p.name, 0) <= now]
        cooling = [p for p in self.providers if self._cooldown.get(p.name, 0) > now]
        errors: list[str] = []
        for p in ready + cooling:
            try:
                out = p.translate(text, direction)
                if out:
                    self._cooldown.pop(p.name, None)
                    self.last_label = p.label
                    return out
            except Exception as exc:
                self._cooldown[p.name] = time.time() + 45
                errors.append(f"{p.label}: {exc}")
        raise TranslateError("在线翻译全部失败 —— " + "；".join(errors)[:180])

    def close(self) -> None:
        for p in self.providers:
            try:
                p.close()
            except Exception:
                pass


class DeepLProvider:
    name = "deepl"
    label = "DeepL"

    def __init__(self, api_key: str) -> None:
        self.api_key = (api_key or "").strip()
        self.label = "DeepL"

    def translate(self, text: str, direction: str) -> str:
        import requests

        if not self.api_key:
            raise TranslateError("未填写 DeepL API Key（请到设置中填写）")
        base = (
            "https://api-free.deepl.com/v2/translate"
            if self.api_key.endswith(":fx")
            else "https://api.deepl.com/v2/translate"
        )
        target = "EN-US" if direction == "zh2en" else "ZH-HANS"
        try:
            resp = requests.post(
                base,
                headers={
                    "Authorization": f"DeepL-Auth-Key {self.api_key}",
                    "User-Agent": _USER_AGENT,
                },
                json={"text": [str(text)], "target_lang": target},
                timeout=12,
            )
            data = resp.json()
        except Exception as exc:
            raise TranslateError(f"DeepL 请求失败：{exc}") from exc
        if resp.status_code in (401, 403):
            raise TranslateError("DeepL API Key 无效")
        if resp.status_code == 456:
            raise TranslateError("DeepL 本月额度已用完")
        try:
            return str(data["translations"][0]["text"]).strip()
        except Exception as exc:
            msg = data.get("message") if isinstance(data, dict) else None
            raise TranslateError(f"DeepL 返回异常：{msg or resp.status_code}") from exc


class OpenAICompatProvider:
    name = "openai"
    label = "OpenAI 兼容"

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url = (base_url or "https://api.openai.com/v1").strip().rstrip("/")
        self.api_key = (api_key or "").strip()
        self.model = (model or "gpt-4o-mini").strip()

    def translate(self, text: str, direction: str) -> str:
        import requests

        if not self.api_key:
            raise TranslateError("未填写 OpenAI 兼容接口的 API Key（请到设置中填写）")
        target = "English" if direction == "zh2en" else "Simplified Chinese"
        system = (
            "You are a professional subtitle translator. Translate the user's subtitle "
            f"into {target}. Keep it natural, concise and faithful to spoken style. "
            "Preserve line breaks. Output ONLY the translation, without quotes or explanations."
        )
        try:
            resp = requests.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": _USER_AGENT,
                },
                json={
                    "model": self.model,
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": str(text)},
                    ],
                },
                timeout=30,
            )
            data = resp.json()
        except Exception as exc:
            raise TranslateError(f"接口请求失败：{exc}") from exc
        if resp.status_code in (401, 403):
            raise TranslateError("API Key 无效或无权限")
        try:
            content = data["choices"][0]["message"]["content"]
        except Exception as exc:
            msg = data.get("error", {}).get("message") if isinstance(data, dict) else None
            raise TranslateError(f"接口返回异常：{msg or resp.status_code}") from exc
        out = str(content or "").strip()
        if not out:
            raise TranslateError("接口返回了空译文")
        return out


# ---------------------------------------------------------------------------
# 管理器：按配置构建引擎 + LRU 缓存
# ---------------------------------------------------------------------------
class TranslatorManager:
    def __init__(self, config: Any, models_dir=None) -> None:
        self.config = config
        self.models_dir = models_dir
        self._provider: Any = None
        self._signature: tuple | None = None
        self._cache: "OrderedDict[tuple, tuple[str, str]]" = OrderedDict()
        self._max_cache = 512
        self.last_label = ""

    def _signature_for(self, cfg: Any) -> tuple:
        return (
            cfg.engine,
            cfg.deepl_key,
            cfg.openai_base,
            cfg.openai_key,
            cfg.openai_model,
        )

    def _build_provider(self, cfg: Any):
        from .config import MODELS_DIR

        engine = cfg.engine
        if engine == "local":
            return LocalCT2Provider(self.models_dir or MODELS_DIR)
        if engine == "online":
            return ChainProvider([BingWebProvider(), MyMemoryProvider()])
        if engine == "deepl":
            return DeepLProvider(cfg.deepl_key)
        if engine == "openai":
            return OpenAICompatProvider(cfg.openai_base, cfg.openai_key, cfg.openai_model)
        return LocalCT2Provider(self.models_dir or MODELS_DIR)

    def _ensure_provider(self, cfg: Any):
        sig = self._signature_for(cfg)
        if self._provider is None or self._signature != sig:
            self.close()
            self._provider = self._build_provider(cfg)
            self._signature = sig
        self.config = cfg
        return self._provider

    def translate(self, text: str, direction: str = "auto") -> tuple[str, str]:
        """返回 (译文, 提供方显示名)。失败抛出 TranslateError。"""
        text = str(text).strip()
        if not text:
            return "", ""
        actual = resolve_direction(text, direction)
        cfg = self.config
        cache_key = (self._signature_for(cfg), actual, text)
        cached = self._cache.get(cache_key)
        if cached is not None:
            self._cache.move_to_end(cache_key)
            self.last_label = cached[1]
            return cached

        provider = self._ensure_provider(cfg)
        try:
            out = provider.translate(text, actual)
        except TranslateError:
            raise
        except Exception as exc:
            raise TranslateError(f"{type(exc).__name__}: {exc}") from exc
        out = str(out).strip()
        if not out:
            raise TranslateError("翻译引擎返回了空结果")
        label = getattr(provider, "last_label", "") or provider.label
        self.last_label = label
        self._cache[cache_key] = (out, label)
        while len(self._cache) > self._max_cache:
            self._cache.popitem(last=False)
        return out, label

    def close(self) -> None:
        if self._provider is not None:
            try:
                self._provider.close()
            except Exception:
                pass
        self._provider = None
