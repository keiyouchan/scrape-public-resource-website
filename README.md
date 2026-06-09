# 公共资源交易数据爬取

从[全国公共资源交易平台](https://www.ggzy.gov.cn/his/information/pubTradingInfo)按关键词、日期范围、省市筛选，批量下载交易公告列表及详情正文，并导出为 CSV / Excel / Parquet。

支持**全年一键爬取**：按月自动循环，每月独立输出文件，超出平台50页限制时自动跳过并汇总提示。

---

## 文件结构

```
.
├── config.py   # 查询参数与接口配置（每次运行只改这里）
├── main.py     # 爬虫核心逻辑（PublicResource 类 + 主程序入口）
├── output/     # 结果文件输出目录（自动创建，按月份命名）
├── logs/       # 进度日志目录（自动创建）
└── README.md
```

---

## 环境依赖

Python 3.10+

```bash
pip install requests pandas beautifulsoup4 openpyxl
```

---

## 快速开始

**第一步：修改 `config.py` 设置查询条件**

```python
YEAR   = 2022           # 爬取年份
MONTHS = None           # None = 全年(1-12)；或指定月份列表，如 [1, 3, 6]
KEYWORDS = "分布式光伏"  # 关键词；None 表示不过滤
```

**第二步：运行主程序**

```bash
python main.py
```

程序会按月自动循环，每月数据分别保存至 `output/` 目录，详情正文保存至对应的 `_details_` 文件。进度记录在 `logs/progress.json`，中断后重新运行可断点续爬。

---

## 配置说明

### 查询条件（`config.py` 顶部，日常使用只需改这里）

| 变量 | 类型 | 说明 |
|------|------|------|
| `YEAR` | `int` | 爬取年份 |
| `MONTHS` | `list \| None` | `None` = 全年；或指定月份列表，如 `[1, 3, 6]` |
| `KEYWORDS` | `str \| None` | 关键词过滤，`None` 表示不限制 |
| `DEAL_PROVINCE` | `str \| None` | 省份过滤，例如 `"广东"`，`None` 表示不限制 |
| `DEAL_CITY` | `str \| None` | 城市过滤，例如 `"广州"`，`None` 表示不限制 |
| `MAX_PAGES` | `int \| None` | 每月最多爬取页数，`None` 表示爬取全部（平台上限50页） |

### 输出目录设置

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `OUTPUT_DIR` | `"output"` | 列表与详情数据输出目录 |
| `LOG_DIR` | `"logs"` | 进度日志目录 |
| `FILE_PREFIX` | `"rooftop_solar"` | 输出文件名前缀 |
| `JSON_FILE` | `"logs/progress.json"` | 断点续爬进度记录（所有月份共用） |

输出文件名由 `get_file_paths()` 自动生成，格式为：

```
output/{prefix}_{start_date}_{end_date}_{keywords}.csv          # 列表数据
output/{prefix}_{start_date}_{end_date}_{keywords}_details.csv  # 详情数据
```

### 输出格式

当前默认输出 `.csv`（UTF-8 BOM，Excel 可直接打开）。如需其他格式，修改 `get_file_paths()` 中的扩展名即可：

| 扩展名 | 格式 | 说明 |
|--------|------|------|
| `.csv` | CSV | UTF-8 BOM 编码，Excel 可直接打开 |
| `.xlsx` | Excel | 兼容性最好 |
| `.parquet` | Parquet | 大数据量推荐，读写速度快 |

### 接口与请求行为（一般无需修改）

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `REQUEST_INTERVAL` | `5` | 列表页请求间隔（秒） |
| `DETAIL_INTERVAL` | `(5, 10)` | 详情页随机间隔范围（秒），太快容易被封 IP |
| `MAX_RETRIES` | `3` | 遇到网络错误自动重试次数 |
| `TIMEOUT` | `15` | 单次请求超时（秒） |

---

## 输出字段

| 列名 | 文件 | 说明 |
|------|------|------|
| `id` | 列表 + 详情 | 条目唯一标识，用于去重 |
| `projectName` | 列表 + 详情 | 项目名称 |
| `fullText` | 详情文件 | 详情页正文（纯文本，换行替换为空格） |

其余字段（如 `url`、`dealName`、`dealTime` 等）由接口原始返回，字段名以实际响应为准。

---

## 断点续爬

- **列表爬取**：`logs/progress.json` 记录每个月已爬到的页码，中断后重新运行从上次页码继续。
- **详情爬取**：按 `id` 去重，已保存的条目自动跳过。
- 不同月份的进度互不干扰（任务键包含日期范围）。

---

## 50页限制说明

平台对每次查询最多返回50页结果（约1000条）。当某月数据量超出50页时，程序会：
1. 打印警告并跳过该月
2. 在所有月份处理完毕后汇总列出被跳过的月份

**处理超限月份的建议：**
- 按周拆分：手动将 `MONTHS` 改为单月，配合较小的 `START_DATE`/`END_DATE` 范围分批运行
- 按省市筛选：设置 `DEAL_PROVINCE` 或 `DEAL_CITY` 缩小范围

---

## FAQ

**Q：运行后提示"没有找到相关数据"或返回 `code:800`**

服务器对非浏览器请求有反爬检测，可能原因：
1. 当前 IP 被封锁——换网络（VPN 或手机热点）后重试
2. 网站需要 JavaScript 执行后的 Cookie——可改用 Playwright 模拟真实浏览器

**Q：如何只爬某几个月而非全年？**

将 `MONTHS` 设为列表，例如 `MONTHS = [3, 6, 9, 12]`。

**Q：如何只爬列表、不抓详情正文？**

注释掉 `main.py` 末尾的 `pubres.get_all_item_details(...)` 这一行即可。

**Q：如何跨年爬取？**

修改 `YEAR` 后分别运行，每次的输出文件名包含日期范围，不会互相覆盖，也不影响各自的断点续爬进度。
