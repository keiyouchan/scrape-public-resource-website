# =============================================================================
# config.py  —  ggzy.gov.cn 公共资源交易数据爬取 · 配置文件
# 每次运行前只需修改本文件，无需改动 main.py
import calendar
from datetime import datetime


def get_month_date_range(date_str: str) -> tuple[str, str]:
    """输入 YYYY-MM 格式字符串，返回该月第一天和最后一天的日期字符串（YYYY-MM-DD）"""
    dt = datetime.strptime(date_str, "%Y-%m")
    _, last_day = calendar.monthrange(dt.year, dt.month)
    return f"{dt.year:04d}-{dt.month:02d}-01", f"{dt.year:04d}-{dt.month:02d}-{last_day:02d}"


def get_file_paths(start_date: str, end_date: str, keywords: str | None) -> dict:
    """根据日期范围和关键词生成各输出文件的路径。"""
    kw = keywords or "all"
    prefix = f"{FILE_PREFIX}_{start_date}_{end_date}_{kw}"
    return {
        "output_file":  f"{OUTPUT_DIR}/{prefix}.csv",
        "details_file": f"{OUTPUT_DIR}/{prefix}_details.csv",
    }

# =============================================================================

# ── 查询条件（日常只改这里）────────────────────────────────────────────────────
YEAR   = 2022           # 爬取年份
MONTHS = [1]           # None = 全年(1-12)；或指定月份列表，如 [1, 3, 6]

KEYWORDS      = "分布式光伏"   # 关键词；None 表示不过滤
DEAL_PROVINCE = None           # 省份，例如 "广东"；None 表示不过滤
DEAL_CITY     = None           # 城市，例如 "广州"；None 表示不过滤
MAX_PAGES     = None           # 每月最多爬取页数；None = 全部（平台上限50页）

# ── 输出目录 ──────────────────────────────────────────────────────────────────
OUTPUT_DIR  = "output"
LOG_DIR     = "logs"
FILE_PREFIX = "rooftop_solar"   # 输出文件名前缀

# 进度记录文件（所有月份共用；任务键含日期，不同月份互不干扰）
JSON_FILE = "logs/progress.json"
LOG_FILE  = "logs/run.log"   # 兼容保留，当前未使用

# ── 去重设置 ──────────────────────────────────────────────────────────────────
UNIQUE_KEY = "id"   # 用于去重的唯一键字段名

# ── 接口设置（一般无需修改） ───────────────────────────────────────────────────
BASE_URL        = "https://www.ggzy.gov.cn/his/information/pubTradingInfo/getTradList"
DETAIL_BASE_URL = "https://www.ggzy.gov.cn"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/148.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Content-Type": "application/x-www-form-urlencoded",
    "Origin": "https://www.ggzy.gov.cn",
    "Referer": "https://www.ggzy.gov.cn/his/information/pubTradingInfo",
}

SOURCE_TYPE = 1      # 数据来源类型
DEAL_TIME   = "06"   # 交易时间类型

# ── 请求行为（一般无需修改） ───────────────────────────────────────────────────
REQUEST_INTERVAL = 5        # 列表请求间隔（秒）
DETAIL_INTERVAL  = (5, 10)  # 详情请求随机间隔范围（秒），太快容易被封 IP
MAX_RETRIES      = 3        # 遇到网络错误自动重试次数
TIMEOUT          = 15       # 单次请求超时（秒）
