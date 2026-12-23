"""核心逻辑自测（无需打开界面）：字幕跟踪、本地翻译、OCR。

运行：.venv\\Scripts\\python.exe tools\\test_logic.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import AppConfig, MODELS_DIR, local_model_status  # noqa: E402
from core.subtitle_tracker import SubtitleTracker  # noqa: E402
from core.translator import (  # noqa: E402
    LocalCT2Provider,
    TranslateError,
    TranslatorManager,
    resolve_direction,
)

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} {detail}")


def feed(tk: SubtitleTracker, lines, t: float):
    return tk.feed(lines, t)


def test_tracker() -> None:
    print("== 字幕跟踪 ==")
    tk = SubtitleTracker(stable_ms=320, disappear_ms=1200)
    # 1) 同一句持续出现，只输出一次 new
    ev1 = feed(tk, ["今天我们来聊聊人工智能"], 1000.00)
    ev2 = feed(tk, ["今天我们来聊聊人工智能"], 1000.18)
    ev3 = feed(tk, ["今天我们来聊聊人工智能"], 1000.36)
    ev4 = feed(tk, ["今天我们来聊聊人工智能"], 1000.54)
    check("首帧不输出", ev1 == [])
    check("次帧(间隔不足)不输出", ev2 == [])
    check("稳定后输出一条 new", [e.kind for e in ev3] == ["new"] and ev3[0].lines == ["今天我们来聊聊人工智能"])
    check("后续相同帧不再输出", ev4 == [])
    first_id = ev3[0].item_id

    # 2) 短暂空帧不结束；超过 disappear 才 end
    check("短空帧不结束", feed(tk, [], 1001.0) == [])
    end_ev = feed(tk, [], 1002.3)
    check("超时输出 end", [e.kind for e in end_ev] == ["end"] and end_ev[0].item_id == first_id)

    # 3) 新句直接替换（无空档）
    tk2 = SubtitleTracker(stable_ms=320, disappear_ms=1200)
    feed(tk2, ["第一句"], 0.0)
    feed(tk2, ["第一句"], 0.2)
    e = feed(tk2, ["第一句"], 0.4)
    check("第一句 new", [x.kind for x in e] == ["new"])
    feed(tk2, ["第二句完全不同"], 0.6)
    e = feed(tk2, ["第二句完全不同"], 0.8)
    check("新句未稳定不输出", e == [])
    e = feed(tk2, ["第二句完全不同"], 1.0)
    kinds = [x.kind for x in e]
    check("新句确认时同时结束旧句", kinds == ["end", "new"], str(kinds))
    check("新句 id 递增", e[-1].item_id == 2)
    e2 = feed(tk2, ["第二句完全不同"], 1.2)
    check("新句持续帧无事件", e2 == [])

    # 4) 渐进显示：同一句逐渐变长 → update，不产生新卡片
    tk3 = SubtitleTracker(stable_ms=300, disappear_ms=1200)
    feed(tk3, ["大家"], 0.0)
    feed(tk3, ["大家"], 0.2)
    e = feed(tk3, ["大家"], 0.35)
    check("半截字幕先 new", [x.kind for x in e] == ["new"])
    e = feed(tk3, ["大家好欢迎"], 0.5)
    check("逐渐显示同一句 → update", [x.kind for x in e] == ["update"] and e[0].item_id == 1, str(e))
    e = feed(tk3, ["大家好欢迎回到我的频道"], 0.7)
    check("继续变长 → 再次 update", [x.kind for x in e] == ["update"] and e[0].lines == ["大家好欢迎回到我的频道"])
    e = feed(tk3, ["大家好欢迎回到我的频道"], 0.9)
    check("稳定后无事件", e == [])

    # 5) 单帧闪烁（A → B(一帧) → A）不误判
    tk4 = SubtitleTracker(stable_ms=320, disappear_ms=1200)
    feed(tk4, ["稳定的字幕"], 0.0)
    feed(tk4, ["稳定的字幕"], 0.2)
    e = feed(tk4, ["完全不相关的新字幕内容"], 0.4)
    check("单帧干扰不输出", e == [])
    e = feed(tk4, ["稳定的字幕"], 0.6)
    check("回到原字幕不输出", e == [])

    # 6) 仅标点/空格差异视为同一句
    tk5 = SubtitleTracker(stable_ms=320, disappear_ms=1200)
    feed(tk5, ["Hello world"], 0.0)
    e = feed(tk5, ["Hello world"], 0.2)
    e = feed(tk5, ["Hello world"], 0.4)
    e2 = feed(tk5, ["Hello, world!"], 0.6)
    check("标点差异不重复出句", [x.kind for x in e] == ["new"] and e2 == [])

    # 7) OCR 抖动（个别字错）不拆成新句
    tk6 = SubtitleTracker(stable_ms=320, disappear_ms=1200)
    feed(tk6, ["今天天气真不错我们出去走走吧"], 0.0)
    feed(tk6, ["今天天气真不错我们出去走走吧"], 0.2)
    e = feed(tk6, ["今天天气真不错我们出去走走吧"], 0.4)
    e2 = feed(tk6, ["今天天气真不措我们出去走走吧"], 0.6)
    check("单字抖动不产生新句", e2 == [])

    # 8) reset 后 id 仍单调递增
    tk6.reset()
    for i in range(3):
        feed(tk6, ["清空后的新句子"], 10.0 + i * 0.2)
    e = feed(tk6, ["清空后的新句子"], 10.6)
    # 第 2 帧(10.2)时 stable 不足? 10.4 时满足 => new at 10.4
    feed(tk6, ["清空后的新句子"], 10.8)
    feed(tk6, ["第二句新的"], 11.0)
    e_new = feed(tk6, ["第二句新的"], 11.4)
    ids = [x.item_id for x in e_new if x.kind == "new"]
    check("reset 后 id 继续递增不复用", bool(ids) and ids[0] > 1, str(e_new))


def test_translator() -> None:
    print("== 本地离线翻译 ==")
    st = local_model_status()
    check("中→英模型文件完整", st.get("zh2en", False), str(MODELS_DIR))
    check("英→中模型文件完整", st.get("en2zh", False))
    if not all(st.values()):
        return

    mgr = TranslatorManager(AppConfig(engine="local"))
    out, label = mgr.translate("今天我们来聊聊人工智能的未来。", "zh2en")
    print(f"   中→英: {out!r} ({label})")
    check("中→英输出英文", any(c.isascii() and c.isalpha() for c in out) and "人工" not in out)
    check("中→英语义包含 artificial intelligence", "artificial intelligence" in out.lower(), out)

    out2, _ = mgr.translate("Don't worry, everything is going to be okay.", "en2zh")
    print(f"   英→中: {out2!r}")
    check("英→中输出中文", any("\u4e00" <= c <= "\u9fff" for c in out2) and "worry" not in out2.lower())
    check("英→中语义包含 别担心", "别担心" in out2, out2)
    check("英→中不残留中文间空格", " 欢" not in out2 and "， " not in out2, out2)

    # 缓存：第二次应明显更快且结果一致
    t0 = time.perf_counter()
    cached, _ = mgr.translate("今天我们来聊聊人工智能的未来。", "zh2en")
    dt = (time.perf_counter() - t0) * 1000
    check("命中缓存结果一致", cached == out and dt < 5, f"{dt:.2f}ms")

    # auto 方向
    check("auto 中文→zh2en", resolve_direction("今天天气不错", "auto") == "zh2en")
    check("auto 英文→en2zh", resolve_direction("Hello, how are you?", "auto") == "en2zh")

    # 双语字幕（英中两行）：英→中 时中文行保留、英文行翻译并去重
    out3, _ = mgr.translate("Hello everyone, welcome back.\n大家好，欢迎回来。", "en2zh")
    print(f"   双语字幕: {out3!r}")
    check("双语行处理不报错且含译文", out3.count("\n") <= 1 and "大家" in out3, out3)

    # 空输入
    empty, _ = mgr.translate("   ", "zh2en")
    check("空输入返回空", empty == "")

    # 缺失模型时报错信息清晰
    prov = LocalCT2Provider(str(MODELS_DIR / "not_exist"))
    try:
        prov.translate("你好", "zh2en")
        check("缺模型抛出清晰错误", False)
    except TranslateError as exc:
        check("缺模型抛出清晰错误", "本地翻译模型缺失" in str(exc), str(exc))
    mgr.close()


def test_ocr() -> None:
    print("== 本地 OCR ==")
    try:
        from PIL import Image, ImageDraw, ImageFont

        from core.ocr_engine import OcrEngine
    except Exception as exc:
        check("导入 OCR 依赖", False, str(exc))
        return

    img = Image.new("RGB", (960, 150), (12, 14, 20))
    d = ImageDraw.Draw(img)
    font_zh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 40)
    font_en = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 36)
    d.text((40, 18), "今天我们来聊聊人工智能的未来", font=font_zh, fill=(245, 245, 245))
    d.text((60, 86), "Let's talk about the future of AI.", font=font_en, fill=(245, 245, 245))
    bgr = np.array(img)[:, :, ::-1]

    eng = OcrEngine(min_score=0.5)
    eng.warmup()
    t0 = time.perf_counter()
    lines = eng.recognize(bgr)
    ms = (time.perf_counter() - t0) * 1000
    print(f"   识别结果: {lines}  ({ms:.0f} ms)")
    check("识别出两行", len(lines) == 2, str(lines))
    joined = " ".join(lines)
    check("包含中文行", "人工智能" in joined, joined)
    check("包含英文行", "future" in joined.lower(), joined)

    # 白字黑描边 + 视频压缩感（模糊）场景
    from PIL import ImageFilter

    img2 = img.filter(ImageFilter.GaussianBlur(0.8))
    lines2 = eng.recognize(np.array(img2)[:, :, ::-1])
    joined2 = " ".join(lines2)
    check("轻微模糊仍可识别", "人工智能" in joined2 and "future" in joined2.lower(), joined2)


def test_exporting() -> None:
    print("== 导出与复制格式 ==")
    from core.exporting import cards_to_clipboard, cards_to_export, default_export_name

    cards = [
        {"time": "13:42:08", "original": "今天天气不错", "translation": "The weather is nice today.", "status": "done", "error": ""},
        {"time": "13:42:11", "original": "第二句\n两行原文", "translation": "", "status": "failed", "error": "本地翻译模型缺失"},
        {"time": "13:42:14", "original": "第三句", "translation": "", "status": "pending", "error": ""},
    ]
    clip = cards_to_clipboard(cards)
    check("复制全部：正常/失败/翻译中", "[13:42:08] 今天天气不错\nThe weather is nice today." in clip
          and "（翻译失败：本地翻译模型缺失）" in clip and "（翻译中）" in clip, clip)
    txt = cards_to_export(cards, "本地离线模型", "zh2en", time.localtime(0))
    check("导出头部信息", "翻译引擎：本地离线模型" in txt and "语言方向：中 → 英" in txt and "共 3 条" in txt, txt[:200])
    check("导出条目编号与多行缩进", "[01] 13:42:08" in txt and "第二句\n      两行原文" in txt and "[03] 13:42:14" in txt)
    check("导出失败标记", "（翻译失败：本地翻译模型缺失）" in txt and "（未完成）" in txt)
    name = default_export_name()
    check("默认导出文件名", name.startswith("字幕翻译_") and name.endswith(".txt") and len(name) == len("字幕翻译_20261223_134500.txt"))


def test_screen_utils() -> None:
    print("== 抓屏像素转换 ==")
    from PySide6.QtGui import QColor, QImage

    from core.screen_utils import qimage_to_bgr

    # 宽度 760 是 4 的倍数：bytesPerLine == width*3，最容易触发“视图引用已释放内存”的坑
    for w, h in ((760, 112), (782, 82), (603, 51)):
        img = QImage(w, h, QImage.Format.Format_RGB32)
        img.fill(QColor(12, 34, 56))
        img.setPixelColor(w - 1, h - 1, QColor(200, 100, 50))
        arr = qimage_to_bgr(img)
        check(f"{w}x{h} 转换尺寸与通道", arr.shape == (h, w, 3) and arr.dtype == np.uint8)
        check(f"{w}x{h} 返回独立内存（不引用 QImage）", arr.base is None and arr.flags["C_CONTIGUOUS"])
        # BGR 顺序：颜色应还原为 (56, 34, 12)；右下角点 (50, 100, 200)
        check(f"{w}x{h} BGR 像素正确", tuple(int(v) for v in arr[0, 0]) == (56, 34, 12)
              and tuple(int(v) for v in arr[h - 1, w - 1]) == (50, 100, 200), str(arr[h - 1, w - 1]))
        del img  # 释放 QImage 后数据仍应有效
        check(f"{w}x{h} 源图释放后数据仍有效", tuple(int(v) for v in arr[h - 1, w - 1]) == (50, 100, 200))


def test_grab_coords() -> None:
    """回归：非主屏/混合 DPI 下抓屏必须传屏幕相对坐标（传全局坐标会抓到全黑）。"""
    print("== 抓屏坐标（多屏/高 DPI）==")
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QImage

    from core.screen_utils import grab_screen_rect

    class FakePixmap:
        def __init__(self, img):
            self._img = img

        def isNull(self):
            return self._img is None

        def toImage(self):
            return self._img

    class FakeScreen:
        def __init__(self, geom):
            self._geom = QRect(*geom)
            self.calls = []

        def geometry(self):
            return QRect(self._geom)

        def grabWindow(self, win, x, y, w, h):
            self.calls.append((win, x, y, w, h))
            img = QImage(w, h, QImage.Format.Format_BGR888)
            img.fill(QColor(10, 20, 30))
            return FakePixmap(img)

    # 1) 副屏：原点在主屏下方 (-630, 1080)，选区在副屏内
    scr = FakeScreen((-630, 1080, 1707, 1067))
    arr = grab_screen_rect(scr, QRect(-168, 1925, 760, 112))
    check("副屏：抓到图像且尺寸正确", arr is not None and arr.shape == (112, 760, 3), None if arr is None else arr.shape)
    check("副屏：传给 grabWindow 的是屏幕相对坐标（不是全局 -168,1925）",
          scr.calls[-1:] == [(0, 462, 845, 760, 112)], str(scr.calls))
    check("副屏：返回独立内存图像", arr is not None and arr.base is None)

    # 2) 主屏：原点 (0,0) 时相对坐标与全局相同
    scr2 = FakeScreen((0, 0, 1920, 1080))
    grab_screen_rect(scr2, QRect(580, 799, 760, 112))
    check("主屏：坐标与之前一致", scr2.calls[-1:] == [(0, 580, 799, 760, 112)], str(scr2.calls))

    # 3) 选区部分超出屏幕：只抓屏幕内部分
    scr3 = FakeScreen((-630, 1080, 1707, 1067))
    arr3 = grab_screen_rect(scr3, QRect(-700, 2000, 760, 112))
    check("跨屏：按屏幕内交集抓取", scr3.calls[-1:] == [(0, 0, 920, 690, 112)] and arr3 is not None and arr3.shape == (112, 690, 3), str(scr3.calls))

    # 4) 完全在屏幕外：不调用抓屏，返回 None
    scr4 = FakeScreen((0, 0, 1920, 1080))
    arr4 = grab_screen_rect(scr4, QRect(-500, 2000, 760, 112))
    check("屏幕外：返回 None 且不调用 grabWindow", arr4 is None and scr4.calls == [], str(scr4.calls))

    # 5) 真实多屏环境（若存在副屏）验证实抓非全黑
    try:
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QGuiApplication

        app = QApplication.instance() or QApplication([])
        screens = QGuiApplication.screens()
        secondary = [s for s in screens if s.geometry().topLeft().x() != 0 or s.geometry().topLeft().y() != 0]
        if secondary:
            s2 = secondary[0]
            g = s2.geometry()
            dpr = s2.devicePixelRatio()
            r = QRect(g.x() + g.width() // 2 - 200, g.y() + g.height() // 2 - 50, 400, 100)
            real = grab_screen_rect(s2, r)
            # 高 DPI 屏上返回的是物理像素尺寸（逻辑尺寸 × DPR），宽高至少不小于逻辑尺寸
            ok = (
                real is not None
                and real.shape[2] == 3
                and real.shape[0] >= 100 and real.shape[1] >= 400
                and float(real.mean()) > 1.0
            )
            check(
                f"副屏实抓 {s2.name()} 非全黑（{None if real is None else real.shape}，dpr={dpr}，mean={0.0 if real is None else round(float(real.mean()), 1)}）",
                ok,
            )
        else:
            print("  [SKIP] 当前环境只有一块屏幕，跳过副屏实抓")
    except Exception as exc:  # pragma: no cover
        print("  [SKIP] 真实屏幕测试异常：", exc)



if __name__ == "__main__":
    print("Python:", sys.version.split()[0], "| 项目目录:", ROOT)
    print("本地模型状态:", local_model_status())
    test_tracker()
    test_translator()
    test_ocr()
    test_exporting()
    test_screen_utils()
    test_grab_coords()
    print(f"\n合计通过 {PASS} 项，失败 {FAIL} 项")
    sys.exit(1 if FAIL else 0)
