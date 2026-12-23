# 单词乐园

儿童英语音标拼写练习。使用 FastAPI 提供接口，HTML、CSS 和原生 JavaScript 构建页面。

## 启动

项目使用独立的 `.venv` Python 虚拟环境。启动脚本会在缺少 FastAPI 或 Uvicorn 时安装 requirements.txt 中的依赖。

macOS / Linux 在项目根目录运行

```bash
./start.sh
```

Windows 双击 `start.bat` 或在终端运行该文件。启动脚本会在虚拟环境不存在时自动创建。

浏览器打开 http://localhost:8000 。

也可以手动激活环境

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m backend.server
```

Windows PowerShell 使用 `.venv\Scripts\Activate.ps1`。退出环境运行 `deactivate`。

虚拟环境依赖本机 Python，迁移项目时请在目标机器重新创建。测试运行 `python -m unittest discover -s tests -v`。

## 结构

- `backend/practice.py` 提供独立的出题和判题逻辑。
- `backend/data/words.sqlite3` 保存词句、音标、解释和图片路径。
- `backend/storage.py` 管理 SQLite 读写及首次 JSON 迁移。
- `backend/server.py` 提供 FastAPI 路由、权限依赖、请求模型和静态文件服务。
- `backend/templates/manage.html` 保存需要登录才能访问的管理页面。
- `frontend/index.html`、`style.css`、`app.js` 分别负责结构、样式和交互。

点击音标使用浏览器语音合成功能朗读，实际声音取决于系统安装的英语语音。答案忽略首尾空格和大小写。题目随机抽取，可能连续出现同一个单词。

此服务面向本地练习。题目保存在内存中，重启后失效。公开部署时应增加持久化、限流和生产级 HTTP 服务。

## 单词管理与发音

在练习页点击“单词管理”，或打开 http://localhost:8000/manage.html 。可以搜索、添加、编辑和删除单词。修改会保存到 `backend/data/words.sqlite3`，下一次出题时生效。请手动填写与单词对应的音标。

朗读优先请求服务器生成 WAV，macOS 使用系统 `say`，Linux 可使用已安装的 `espeak-ng` 或 `espeak`。系统语音不可用时会尝试浏览器语音合成。语音需要系统英语语音和浏览器音频权限。修改后请重启服务以加载新代码。

管理接口面向本地使用，没有登录验证。请勿直接暴露到公网。

## 逐步提示

练习开始仅显示音标。朗读结束后可点击“显示中文解释”，有图片时还可点击“显示图片”。语音不可用时仍可继续查看提示。每换一题，提示会收起。

在单词管理页编辑中文解释，或上传 PNG、JPEG、WebP、GIF 图片，单张最大 2 MB。图片保存于 `frontend/uploads/`，备份词库时请同时备份该目录。初始词库已补充中文解释，图片需自行添加。

## 单词和句子练习

词句管理支持输入单个英文单词或多词句子，最长 300 个字符，音标最长 600 个字符。句子音标需手动填写。练习答案支持空格和换行，判题忽略大小写、重复空白及末尾的句号、问号和感叹号。句中标点仍需匹配。词库附有两条示例句子。

## 批量导入

在「词句管理」的「批量导入」区域下载 CSV 模板，或选择自己的 UTF-8 CSV、Excel .xlsx 文件。第一行表头填写 `word,ipa,meaning`，也支持「英文单词、音标、中文解释」。英文和音标必填，中文解释选填。Excel 读取第一个工作表，旧版 .xls 请先另存为 .xlsx。

点击「检查表格」查看校验结果，再点击「确认导入」。重复词句自动跳过，有无效行时整批不写入。每次最多 5 MB、5000 行。图片可在导入后逐条编辑添加。

## SQLite 数据库

首次启动时自动将 `backend/data/words.json` 中的词句迁移至 `backend/data/words.sqlite3`。原 JSON 文件保留，后续启动不再重复导入。若没有 JSON 文件，将初始化空库。

词句管理和批量导入直接读写 SQLite。图片文件仍保存在 `frontend/uploads/`，数据库记录图片路径。备份时先停止服务，再复制数据库和图片目录。数据库已加入 Git 忽略列表，需自行备份和迁移。

如需从旧 JSON 重新建立数据库，请先停止服务并备份现有数据库，再移走数据库文件。下次启动将重新迁移 JSON，期间的数据库修改需自行恢复。

## 管理员与分组

进入「词句管理」时需要登录。当前固定账号和密码均为 `admin`。登录会话最长 8 小时，服务重启后需重新登录。退出登录会立即结束当前会话。

每条词句可设置一个年级（1 至 12 年级）和一个单元名称（例如 Unit 1）。管理页支持按年级、单元组合筛选，也可以筛选未分组数据。已有数据默认未分组，可编辑补充。

CSV 和 XLSX 可选填写 `grade`、`unit` 列，也支持中文表头「年级」「单元」。重复词句仍会跳过，已有词句的分组不会被导入覆盖。

当前固定凭据适合本地开发。公开部署前请更换强密码，使用 HTTPS、安全会话存储和登录限流。

管理列表采用可折叠目录，按年级和单元两级展示。点击单元可查看、编辑和删除词句，也可在该单元内新增。支持全部展开、全部折叠及搜索。目录由已有词句的分组字段生成。

## 随机练习设置

练习页可选择全部或指定年级，再选择全部或指定单元。切换范围或模式会立即随机出题，换题时尽量避免连续重复。

模式包含音标写词句、看中文写单词、中译英句子。中文模式只抽取有中文解释的对应词句。句子模式按包含空格的多词条目识别。范围内没有符合条件的数据时页面会提示调整设置。

## FastAPI 开发

接口文档位于 http://localhost:8000/docs ，OpenAPI 定义位于 http://localhost:8000/openapi.json 。

也可以运行 `python -m uvicorn backend.server:app --host 127.0.0.1 --port 8000 --reload` 开发调试。当前管理员会话保存在进程内，请使用单个 worker。可用环境变量 HOST、PORT 修改启动地址和端口。

运行完整测试前安装开发依赖 `python -m pip install -r requirements-dev.txt`，然后运行 `python -m unittest discover -s tests -v`。
