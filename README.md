# 字幕同传 v1.0.1

实时视频字幕识别与翻译小工具：用截图软件风格的**选区框**框住正在播放的视频字幕，软件持续抓取框内画面 → 本机 OCR 识别 → **默认用本地离线模型翻译** → 每句原文和译文按顺序出现在主面板的台词列表里，可复制、导出。

- **默认零第三方接口**：OCR（RapidOCR / PP-OCRv4 中英模型）与翻译（Helsinki opus-mt 中英双向，CTranslate2 int8）全部在你电脑上运行，不联网、不上传画面或文字。
- 在线翻译（必应 + MyMemory）、DeepL、OpenAI 兼容接口只是设置里的可选项，只有你主动选择才会联网。

> 当前版本：**v1.0.1**。提供两种成品：桌面 **`字幕同传-1.0.1-安装包.exe`**（下一步 → 下一步安装向导，自动建快捷方式、可卸载）和免安装绿色版 `字幕同传\字幕同传.exe`；两者都自带全部运行库与离线模型，不需要装 Python。

---

## 快速开始

### 方式一：安装版（推荐，下一步 → 下一步）

双击桌面上的 **`字幕同传-1.0.1-安装包.exe`**，按向导弹几次「下一步」即可：

1. **许可协议** → 选「我同意此协议」；**选择目标位置**（默认 `C:\Users\你的用户名\AppData\Local\Programs\字幕同传`，普通用户权限即可，不弹 UAC）；**选择附加任务**（默认勾选创建桌面快捷方式）；点「安装」→「完成」。
2. 安装完成后完成页默认勾选「运行 字幕同传」，也可以之后从桌面快捷方式或开始菜单「字幕同传」启动。
3. 卸载：Windows「设置 → 应用 → 已安装的应用」里卸载「字幕同传」，或用开始菜单里的「卸载 字幕同传」。卸载会同时删除 `data` 配置与快捷方式。

安装版安装后的目录结构与绿色版相同（`字幕同传.exe` + `_internal\` + `models\` + `data\` + `unins000.exe`）。
安装包本身用开源 **Inno Setup 6** 制作（中文向导），不会联网、不会安装其他捆绑软件。

### 方式二：绿色版（免安装）

双击桌面文件夹 **`字幕同传`** 里的 **`字幕同传.exe`** 即可（Windows 10/11 64 位）。目录结构：

```
字幕同传\
├─ 字幕同传.exe          主程序（无控制台窗口，带图标）
├─ 使用说明.txt          给使用者的说明
├─ _internal\            运行库（Qt、RapidOCR、onnxruntime、OpenCV、CTranslate2 等）
├─ models\               离线翻译模型（opus-mt-zh-en / opus-mt-en-zh，共 161MB）
└─ data\                 首次运行后自动生成：config.json、rapidocr 配置
```

- 整个文件夹可**整体复制/移动到任意位置**（不要单独挪走 exe，也不要删 `models` 和 `_internal`）。
- 关闭主面板即退出；删除整个文件夹即卸载，不写注册表。
- 打包版与源码版功能完全一致，共用同一份 `core/` `ui/` 代码。

### 方式三：源码运行

1. 双击 **`启动字幕同传.bat`**（无控制台窗口）。  
   也可以命令行运行：`.venv\Scripts\python.exe main.py`（能看到日志输出，方便排查）。
2. 桌面上会出现两部分：
   - **主面板**（右上角，深色）：状态、翻译方向、开始/暂停、台词列表；
   - **选区框**（屏幕下方居中）：截图工具风格的蓝紫色框 + 上方工具栏。
3. 拖动选区框（拖工具栏左侧的 `⋮⋮` 握把，或拖外框空白处）盖住视频字幕，拖边角手柄微调大小，让字幕**完整落在框内**。
4. 点主面板的 **「开始监听」**（或选区框工具栏的「开始」）。**开始后选区框会自动隐身**，不遮挡视频画面；之后每出现一句新字幕，就会自动识别并翻译，按顺序追加到「台词记录」里。
5. 想重新对准字幕时，点主面板的 **「暂停监听」**：选区框会立即重新显示（带边框、手柄和工具栏），拖好位置后再点「开始 / 继续」即可，选区框再次隐身。

### 没有合适的视频？用模拟字幕窗口试一下

先运行 `.venv\Scripts\python.exe tools\demo_video.py`（一个循环播放中英字幕的置顶模拟画面），再启动软件：**首次启动时默认选区框正好套在它的字幕上**，直接点「开始监听」即可看到完整效果。

---

## 界面与操作说明

### 选区框

| 操作 | 说明 |
|---|---|
| 移动 | 拖工具栏左侧 `⋮⋮` 握把，或拖外框空白处；锁定后不可移动 |
| 缩放 | 8 个手柄：4 个角 + 4 条边中点，最小 140×36，自动限制在屏幕内 |
| 监听中隐身 | 点「开始」后整个选区框（边框、手柄、工具栏）自动隐藏，不挡画面；**暂停后重新显示**，方便调整位置 |
| 开始 / 暂停 / 继续 | 待机/暂停时可用选区框工具栏按钮；监听中选区框已隐藏，请用主面板的「暂停监听」唤回它（暂停时两者同步） |
| 清空 / 退出 | 清空台词记录 / 关闭软件 |
| 锁定位置 | 锁定后边框和手柄变灰，避免看视频时误拖 |
| 自动避让 | 选区靠近屏幕顶部时，工具栏会自动翻到选区**下方** |
| 不挡画面 | 选区内部没有窗口区域，鼠标点击直接穿透到视频；边框、手柄、工具栏都画在选区外侧，不会被截进画面 |

选区位置、大小、锁定状态会记住；暂停时选区框为琥珀色并显示已监听时长（待机蓝紫、监听中自动隐身、暂停琥珀；监听时长同步显示在主面板与选区框工具栏）。

### 主面板

- **标题栏**：状态胶囊（已就绪 / 监听中 / 已暂停 / 引擎异常）、面板置顶、设置、最小化、关闭（退出程序）。拖标题栏空白处可移动面板，拖右下角斜纹可缩放。
- **翻译方向**：`中 → 英` / `英 → 中` / `自动`（自动按每句文字判断：含中文按中译英，纯英文按英译中）。
- **开始/暂停监听**：主按钮；右侧三个图标按钮依次为 **清空记录**、**导出 TXT**、**复制全部**（鼠标悬停有提示）。
- **引擎徽标**（如「本地离线」）：点击直接打开设置。
- **台词记录**：每条卡片包含序号、时间、翻译引擎标签、复制按钮、原文（灰色小字）和译文（白色大字）。新卡片淡入并自动滚到底；向上翻看时自动跟随会暂停，滚回底部恢复（列表右上角有提示）。
- **翻译失败**：卡片上显示失败原因，点击卡片可重试（例如切到在线引擎但网络断开、或 API Key 未填）。
- **轻提示**：复制成功、导出路径、设置已保存等会以悬浮提示显示在面板顶部。

---

## 翻译引擎设置

点击主面板的 ⚙ 或引擎徽标打开「设置」：

| 引擎 | 说明 |
|---|---|
| **本地离线模型**（默认） | `models/opus-mt-zh-en`（中→英）与 `models/opus-mt-en-zh`（英→中），CTranslate2 int8 量化，各约 81 MB，CPU 上单句约 30–100 ms。完全离线 |
| 在线翻译（免 Key） | 必应网页翻译为主，MyMemory 为备援；自动记住可用的一方，失效方冷却 45 秒。需要联网，字幕原文会发给第三方 |
| DeepL API | 需填 API Key（免费版以 `:fx` 结尾会自动走 api-free 地址） |
| OpenAI 兼容接口 | 填 Base URL / API Key / 模型名，兼容 OpenAI、DeepSeek、通义、Ollama 等 `/chat/completions` 服务 |

其他可调项：

- **抓屏间隔**（80–600ms，默认 180）：越小越跟手、越吃 CPU。
- **文字稳定确认**（150–1000ms，默认 320）：同一段文字连续稳定这么久才算一句，过滤半截字幕与闪烁。
- **字幕消失判定**（600–4000ms，默认 1200）：字幕消失或换成无关新句超过这么久才视为断句；相邻文字只差个别字/标点/包含关系时视为同一句（字幕逐渐显示会原地更新并重新翻译，不会拆成两张卡片）。
- **译文字号**（13–26px）：即时生效。
- **最多保留台词**（30–1000 条，默认 300）：超出后移除最早的卡片。
- **翻译面板置顶**：开关。

---

## 隐私与网络

- 默认配置下（本地离线模型）：**不产生任何网络请求**；画面抓取只发生在选区内部，图像与文本不离开本机。
- 只有你在设置里主动切到「在线翻译 / DeepL / OpenAI 兼容」时，字幕原文才会发送给对应服务；切回本地即恢复纯离线。
- 首次安装依赖需要联网（PyPI）；模型已随目录提供，无需再下载。

---

## 目录结构

```
翻译视频软件/
├─ 启动字幕同传.bat        源码方式启动（pythonw，无控制台）
├─ build_exe.bat           一键重新打包绿色版 exe（输出到 build\dist\字幕同传\）
├─ build_installer.bat     构建安装包（Inno Setup，输出到 build_tools\dist_installer\ 并复制到桌面）
├─ subtitle_translate.spec PyInstaller 打包配置（onedir、无控制台）
├─ assets/
│  ├─ app.ico              exe 图标（多尺寸，由界面 logo 生成）
│  ├─ app.png              图标预览
│  └─ 使用说明.txt         打包版附带的说明文档源文件
├─ installer/              安装包工程（Inno Setup）
│  ├─ installer.iss        安装脚本：中文向导、开始菜单/桌面快捷方式、卸载项
│  ├─ wizard.bmp           向导左侧配图 164×314
│  ├─ wizard_small.bmp     向导右上小图 55×58
│  ├─ ChineseSimplified.isl  Inno Setup 简体中文语言文件（官方 Unofficial 翻译）
│  └─ make_wizard_images.py  重新生成两张配图
├─ main.py                 程序入口
├─ requirements.txt        依赖清单
├─ README.md
├─ core/
│  ├─ config.py            配置路径、默认值、校验、模型完整性检查
│  ├─ subtitle_tracker.py  字幕句子状态机（稳定确认/相似合并/消失判定/渐进更新）
│  ├─ ocr_engine.py        RapidOCR 封装（分辨率限制、多行合并、排序）
│  ├─ translator.py        离线 CTranslate2 翻译 + 在线/DeepL/OpenAI 提供器 + 缓存
│  ├─ pipeline.py          OcrWorker / TranslateWorker 两个后台 QThread
│  ├─ exporting.py         复制全部 / 导出 TXT 的格式化
│  ├─ screen_utils.py      QImage → BGR ndarray（独立内存副本，避免悬空引用）
│  └─ controller.py        总控：抓屏定时器、事件分发、设置、导出、退出
├─ ui/
│  ├─ theme.py             配色、字体、图标绘制、全局 QSS
│  ├─ widgets.py           图标按钮、状态胶囊、开关、步进器、轻提示、缩放手柄
│  ├─ overlay.py           选区框 + 工具栏
│  ├─ panel.py             主面板 + 台词卡片 + 空状态
│  └─ settings_dialog.py   设置对话框
├─ models/
│  ├─ opus-mt-zh-en/       Helsinki-NLP/opus-mt-zh-en → CTranslate2 int8
│  └─ opus-mt-en-zh/       Helsinki-NLP/opus-mt-en-zh → CTranslate2 int8
├─ data/                   运行时生成：config.json（窗口位置/偏好）、rapidocr 配置
├─ tools/
│  ├─ demo_video.py        模拟字幕视频窗口（体验/测试用）
│  ├─ test_logic.py        核心逻辑自测（54 项）
│  └─ test_ui.py           离屏 UI 自动化测试（61 项，不干扰桌面）
└─ .venv/                  Python 3.12 虚拟环境（PySide6-Essentials 等）
```

## 打包成 exe

打包用 **PyInstaller 6（onedir + windowed）**，配置在 `subtitle_translate.spec`，双击 `build_exe.bat` 即可重新生成：

```powershell
# 等价命令（需要 pyinstaller：.venv\Scripts\python.exe -m pip install pyinstaller）
.venv\Scripts\pyinstaller.exe --noconfirm --clean --workpath build\work --distpath build\dist subtitle_translate.spec
xcopy /E /I /Y models build\dist\字幕同传\models
```

产物为 `build\dist\字幕同传\`（约 570MB），把整个文件夹拷走即可。

- **模型外置**：`models\` 不放进 `_internal`，与 exe 同级——`core/config.py` 的 `app_root()` 在 `sys.frozen` 时返回 exe 目录，配置 `data\` 也在 exe 旁边（便携）。
- **RapidOCR 数据**：`collect_data_files("rapidocr_onnxruntime")` 收集 `config.yaml` 与 3 个 ONNX 模型；运行时按 `__file__` 定位，`_prepare_config()` 每次启动重写 `data\rapidocr_subtitle_config.yaml`（所以文件夹移动后路径自动更新）。
- **CTranslate2**：其 `__init__.py` 用 `os.add_dll_directory` + glob 加载包目录下的 DLL，需 `collect_dynamic_libs("ctranslate2")` 把 `ctranslate2.dll` / `libiomp5md.dll` 等放进 `_internal\ctranslate2\`。
- **onnxruntime / OpenCV**：用 PyInstaller 自带 hook 收集 DLL 与 Qt 插件，无需手写。
- **缩小体积**：spec 的 `excludes` 排除了 torch、transformers、matplotlib、scipy、pandas、tkinter 等未用到的包；体积大头是 OpenCV（126MB）、PySide6（75MB）、CTranslate2（66MB）、onnxruntime（45MB）、离线模型（161MB）。
- 打包是文件夹版而不是单文件：单文件每次启动都要把 570MB 解压到临时目录，启动会慢很多，也更容易被杀毒软件误报。

## 制作安装包（Inno Setup）

桌面上的 **`字幕同传-1.0.1-安装包.exe`** 由开源工具 **Inno Setup 6** 制作，脚本在 `installer\installer.iss`：

```powershell
# 先有绿色版目录（build_exe.bat 的产物 build\dist\字幕同传），然后：
build_installer.bat
# 等价于：
build_tools\InnoSetup605\app\ISCC.exe installer\installer.iss
# 也可以直接指定绿色版目录（比如桌面那份）：
build_tools\InnoSetup605\app\ISCC.exe "/DAppSourceDir=C:\Users\75882\Desktop\字幕同传" installer\installer.iss
```

- **产物**：`build_tools\dist_installer\字幕同传-1.0.1-安装包.exe`（约 255MB，LZMA2/max 压缩，编译约 100 秒）。
- **安装行为**：中文向导（欢迎/许可/目标目录/附加任务/安装/完成），`PrivilegesRequired=lowest` 安装到 `%LOCALAPPDATA%\Programs\字幕同传`，无需管理员权限、不弹 UAC；默认创建桌面快捷方式与开始菜单「字幕同传」「卸载 字幕同传」；写入 `HKCU\...\Uninstall\{7E2F…}_is1` 卸载项（设置→应用里可见）；卸载时通过 `[UninstallDelete]` 一并删除运行生成的 `data\`。
- **不想装 Inno Setup**：`build_tools\InnoSetup605\` 是用 innoextract 从官方 `innosetup-6.0.5.exe` 解出来的便携编译器（`ISCC.exe` + `ISCCmplr.dll` + `Setup.e32` 等，约 11MB，已加入 `.gitignore`），解压即用。
- **中文界面**：`installer\ChineseSimplified.isl` 来自官方 issrc 仓库 `Files/Languages/Unofficial`（6.0.3+ 版本）；`[Languages]` 指向它即可。注意 `installer.iss` 必须保存为 **UTF-8 with BOM**，否则中文会被 Inno 当 ANSI 解析。
- **配图**：`installer\make_wizard_images.py` 用 Pillow 按软件品牌色（`#6D8BFF`/`#8B5CF6`、深色底）生成 `wizard.bmp`(164×314) 与 `wizard_small.bmp`(55×58)。
- 命令行静默安装 / 卸载（脚本自动化用）：`字幕同传-1.0.1-安装包.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR="D:\某目录"`；卸载 `unins000.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART`。在 Git Bash 里调用时要加 `MSYS2_ARG_CONV_EXCL="*"`，否则 MSYS 会把 `/VERYSILENT` 当路径改写掉。

## 运行测试

```powershell
.venv\Scripts\python.exe tools\test_logic.py   # 字幕跟踪、本地翻译、OCR、导出格式
.venv\Scripts\python.exe tools\test_ui.py      # 面板 / 设置 / 选区框交互（离屏）
```

## 技术细节

- **抓屏**：`QScreen.grabWindow(0, x, y, w, h)` 只抓选区，返回 `QImage::Format_BGR888` → numpy；主线程定时抓帧，上一帧 OCR 未完成就跳过本帧，避免堆积。**坐标必须相对该屏幕左上角**（`core/screen_utils.grab_screen_rect()` 用 `inter.x() - screen.geometry().x()` 换算）：主屏原点为 (0,0) 时全局坐标与相对坐标相同，但在副屏/混合 DPI 屏上传全局坐标会抓到全黑图像，OCR 永远为空。高 DPI 屏返回的是物理像素尺寸（逻辑 760×124 → 1140×186），OCR 直接使用更清晰的物理像素。
- **OCR**：RapidOCR（`rapidocr-onnxruntime` 1.4.4，PP-OCRv4 det + rec，中英混排）。针对字幕条把检测最大边限制为 960（默认按短边放大到 736 会把字幕条放大数倍、耗时约 600ms，调整后约 70–90ms/帧）；过小的选区会先放大再识别。结果按纵向重叠合并成行、从左到右排序。
- **翻译**：opus-mt 模型用 `ct2-transformers-converter --quantization int8` 转换；运行时用 `ctranslate2.Translator` + `sentencepiece`（中文路径下 SentencePiece 改为读字节流加载以兼容非 ASCII 目录）。英译中会去掉模型在中文分句间留下的空格；双语字幕（中英两行）会保留原语言行并与译文去重。
- **线程模型**：主线程负责界面与抓屏；`OcrWorker`、`TranslateWorker` 两个常驻线程各自通过队列串行处理，结果用 Qt 信号回主线程；每张卡片带 `ver`，渐进更新或清空后到达的过期译文会被丢弃。
- **界面**：PySide6（Qt 6.12）+ Fusion 风格 + 自定义 QSS；无边框圆角半透明窗口 + 阴影；Segoe MDL2 Assets 单色图标；`QRegion` 掩码实现选区内部鼠标穿透。

## 已知限制与后续可做

- **监听中选区框是隐藏的**，此时不能拖动；点主面板「暂停监听」即可让它重新显示并调整，再点「继续」恢复（选区位置不变）。
- 只有把字幕**完整框进选区**才能读到整句：框太窄会在边缘截断文字（建议框比字幕宽出 10–20px，单行高约 60–110px）。
- 独占全屏（DirectX exclusive）游戏画面可能抓不到；普通播放器、浏览器（B 站/YouTube 等）和窗口化视频正常。
- 选区框可以拖到任意一块显示器上（多屏、不同缩放比例均可），抓屏按选区所在屏幕裁剪。
- 本地模型译文质量中等（明显好于逐词直译，但不如大模型/DeepL）；对口语、专有名词可能生硬，可切在线或填 API Key 对比。
- 默认没有全局快捷键、系统托盘、开机自启；关闭主面板即退出程序。
- 依赖 `models/` 与 `.venv/` 目录完整；搬移软件时请整个文件夹一起移动（路径含中文已适配）。
- 已有 PyInstaller 文件夹版 exe（`字幕同传.exe`），启动约 2–4 秒；未做单文件 exe 与代码签名（未签名 exe 可能被个别杀毒软件误报）。
- 后续可做：全局热键、托盘最小化、只显示译文模式、字幕悬浮窗（在选区下方实时显示译文）、读取本地视频字幕轨等。

## 模型与许可

- OCR：RapidOCR（Apache-2.0），模型 PP-OCRv4（百度 PaddleOCR，Apache-2.0）。
- 翻译模型：Helsinki-NLP `opus-mt-zh-en`、`opus-mt-en-zh`（CC-BY-4.0），经 CTranslate2 int8 转换用于本机推理。
- 若重新生成模型（需临时安装 torch/transformers）：`ct2-transformers-converter --model Helsinki-NLP/opus-mt-zh-en --output_dir models/opus-mt-zh-en --quantization int8 --copy_files source.spm target.spm vocab.json`（旧版 `pytorch_model.bin` 需先用 `torch.load(..., weights_only=False)` 重存）；en-zh 同理。
- 不想装 torch 时，也可直接从 HF 镜像下载社区转换好的 int8 权重（已验证可用，含 `model.bin` / `config.json` / `source.spm` / `target.spm` / `vocab.json`，每个约 81MB）：
  - `https://hf-mirror.com/sankity/opus-mt-zh-en-ct2-int8/resolve/main/<文件名>` → `models/opus-mt-zh-en/`
  - `https://hf-mirror.com/sankity/opus-mt-en-zh-ct2-int8/resolve/main/<文件名>` → `models/opus-mt-en-zh/`
