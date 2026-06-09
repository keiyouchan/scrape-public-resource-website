# %%
import time
import random
import logging
import requests
import pandas as pd
from pathlib import Path
from typing import Optional
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import json
import os

os.chdir(Path(__file__).parent)  # 切换到脚本所在目录，确保相对路径正确
os.makedirs("output", exist_ok=True)
os.makedirs("logs", exist_ok=True)

import config


# %%
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def _build_session(headers: dict, max_retries: int = 3) -> requests.Session:
    """创建带重试策略的 Session。"""
    session = requests.Session()
    session.headers.update(headers)
    retry = Retry(
        total=max_retries,
        backoff_factor=1.0,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


class PublicResource:
    """
    ggzy.gov.cn 公共资源交易数据爬取封装。

    Parameters
    ----------
    start_date       : 查询起始日期（YYYY-MM-DD）
    end_date         : 查询截止日期（YYYY-MM-DD）
    headers          : HTTP 请求头
    base_url         : 列表接口地址
    source_type      : SOURCE_TYPE 参数
    deal_time        : DEAL_TIME 参数
    request_interval : 列表请求间隔秒数
    max_retries      : 单次请求最大重试次数
    timeout          : 单次请求超时秒数
    """

    def __init__(
        self,
        start_date: str,
        end_date: str,
        headers: dict = config.HEADERS,
        base_url: str = config.BASE_URL,
        source_type: int = config.SOURCE_TYPE,
        deal_time: str = config.DEAL_TIME,
        request_interval: float = config.REQUEST_INTERVAL,
        max_retries: int = config.MAX_RETRIES,
        timeout: int = config.TIMEOUT,
    ):
        self.start_date = start_date
        self.end_date = end_date
        self.headers = headers
        self.base_url = base_url
        self.source_type = source_type
        self.deal_time = deal_time
        self.request_interval = request_interval
        self.timeout = timeout
        self.session = _build_session(headers, max_retries)

    def __repr__(self) -> str:
        return (
            f"PublicResource(start={self.start_date}, end={self.end_date}, "
            f"source_type={self.source_type}, deal_time={self.deal_time})"
        )


    # ------------------------------------------------------------------
    # 核心请求
    # ------------------------------------------------------------------

    def get_json(
        self,
        page_number: int = 1,
        findtxt: Optional[str] = None,
        deal_province: Optional[str] = None,
        deal_city: Optional[str] = None,
    ) -> Optional[dict]:
        """发送 POST 请求获取指定页码的原始 JSON 数据。"""
        payload: dict = {
            "SOURCE_TYPE": self.source_type,
            "DEAL_TIME": self.deal_time,
            "TIMEBEGIN": self.start_date,
            "TIMEEND": self.end_date,
            "PAGENUMBER": page_number,
        }
        if findtxt is not None:
            payload["FINDTXT"] = findtxt
        if deal_province is not None:
            payload["DEAL_PROVINCE"] = deal_province
        if deal_city is not None:
            payload["DEAL_CITY"] = deal_city

        try:
            response = self.session.post(self.base_url, data=payload, timeout=self.timeout)
            response.raise_for_status()
            time.sleep(self.request_interval)
            return response.json()
        except requests.RequestException as e:
            logger.error("请求失败 (page=%d): %s", page_number, e)
            return None

    # ------------------------------------------------------------------
    # 进度日志
    # ------------------------------------------------------------------

    def get_task_key(self, findtxt: Optional[str]) -> str:
        """根据当前的搜索条件，生成一个唯一的任务标识字符串。"""
        return f"{self.start_date}_{self.end_date}_{findtxt}"


    def read_last_scraped_page(self, findtxt: Optional[str], log_filepath: str = config.JSON_FILE) -> int:
        """读取该搜索配置上一次成功爬取到的最新页码。如果没爬过，返回 0。"""
        path = Path(log_filepath)
        if not path.exists():
            return 0

        try:
            with open(path, "r", encoding="utf-8") as f:
                tasks = json.load(f)

            task_key = self.get_task_key(findtxt)
            if task_key in tasks:
                last_page = tasks[task_key].get("last_scraped_page", 0)
                logger.info("找到历史任务记录！[%s 至 %s | 关键词: %s]，上次已爬至第 %d 页。",
                            self.start_date, self.end_date, findtxt, last_page)
                return last_page
        except Exception as e:
            logger.error("读取任务日志失败，默认从头开始: %s", e)

        return 0


    def save_task_progress(self, findtxt: Optional[str], current_page: int, total_pages: int,
                           log_filepath: str = config.JSON_FILE) -> None:
        """实时更新并保存当前任务的进度。"""
        path = Path(log_filepath)
        tasks = {}

        if path.exists() and path.stat().st_size > 0:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    tasks = json.load(f)
            except Exception:
                tasks = {}

        task_key = self.get_task_key(findtxt)
        tasks[task_key] = {
            "start_date": self.start_date,
            "end_date": self.end_date,
            "keywords": findtxt,
            "last_scraped_page": current_page,
            "total_pages": total_pages,
            "update_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

        logger.info("更新任务进度: [%s 至 %s | 关键词: %s]，已爬至第 %d 页 / 共 %d 页。",
                    self.start_date, self.end_date, findtxt, current_page, total_pages)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(tasks, f, ensure_ascii=False, indent=4)

    # ------------------------------------------------------------------
    # 摘要 / 列表
    # ------------------------------------------------------------------

    def get_summary(
        self,
        page_number: int = 1,
        findtxt: Optional[str] = None,
        deal_province: Optional[str] = None,
        deal_city: Optional[str] = None,
    ) -> dict:
        """返回总记录数和总页数。"""
        ret = self.get_json(page_number, findtxt, deal_province, deal_city)
        data = ret.get("data", {}) if ret else {}
        return {
            "total_records": data.get("total", 0),
            "total_pages": data.get("pages", 0),
        }


    def read_scraped_data(self, output_file: Optional[str] = None) -> pd.DataFrame:
        """从文件读取已爬取的数据，支持 .csv / .xlsx / .parquet。"""
        if output_file is None:
            logger.error("未指定 output_file，无法读取数据。")
            return pd.DataFrame()

        path = Path(output_file)
        if not path.exists():
            logger.warning("文件不存在，返回空 DataFrame: %s", path)
            return pd.DataFrame()

        suffix = path.suffix.lower()
        try:
            if suffix == ".csv":
                df = pd.read_csv(path, encoding="utf-8-sig")
            elif suffix in (".xlsx", ".xls"):
                df = pd.read_excel(path)
            elif suffix == ".parquet":
                df = pd.read_parquet(path)
            else:
                raise ValueError(f"不支持的文件格式：{suffix}，请使用 .csv / .xlsx / .parquet")
            logger.info("成功读取文件：%s（共 %d 行）", path, len(df))
            return df
        except Exception as e:
            logger.error("读取文件失败 (%s): %s", path, e)
            return pd.DataFrame()


    def read_scraped_logs(self, log_filepath: str = config.LOG_FILE) -> set:
        """从日志文件中读取已爬取的页码集合。"""
        logs = Path(log_filepath)
        if not logs.exists():
            logger.info("创建日志: %s", log_filepath)
            return set()
        try:
            with open(log_filepath, "r", encoding="utf-8") as f:
                pages = {int(line.strip()) for line in f if line.strip().isdigit()}
            logger.info("已从日志加载 %d 个已爬取成功的页码，后续将直接跳过。", len(pages))
            return pages
        except Exception as e:
            logger.error("读取日志文件失败 (%s): %s", log_filepath, e)
            return set()


    def read_unique_keys(self,
                         output_file: Optional[str] = None,
                         key_column: str = config.UNIQUE_KEY) -> set:
        """从文件读取已爬取数据的唯一键集合，用于去重。"""
        df = self.read_scraped_data(output_file=output_file)
        if key_column not in df.columns:
            logger.warning("唯一键列 '%s' 不存在，无法进行去重。", key_column)
            return set()
        unique_keys = set(df[key_column].dropna().astype(str))
        logger.info("已加载 %d 个唯一键用于去重。", len(unique_keys))
        return unique_keys


    def get_item_list(
        self,
        page_number: int = 1,
        findtxt: Optional[str] = None,
        deal_province: Optional[str] = None,
        deal_city: Optional[str] = None,
    ) -> pd.DataFrame:
        """获取指定页码的数据列表，返回 DataFrame。"""
        time.sleep(1)  # 列表页固定间隔，详情页随机 5-10 秒，避免过快导致封禁
        ret = self.get_json(page_number, findtxt, deal_province, deal_city)
        if ret is None:
            return pd.DataFrame()
        records = ret.get("data", {}).get("records", [])

        result = pd.DataFrame(records)
        result = result.drop_duplicates(subset=[config.UNIQUE_KEY]) if records else pd.DataFrame()
        drop_col = {
            "deadline",
            "dataSources",
            "dataSourcesText",
            "transactionSourcesPlatform",
            "transactionSourcesPlatformText",
            "businessType",
        }
        result.drop(columns=[col for col in drop_col if col in result.columns], inplace=True)
        return result


    def get_all_item_list(
        self,
        output_file: str,
        max_pages: Optional[int] = None,
        findtxt: Optional[str] = None,
        deal_province: Optional[str] = None,
        deal_city: Optional[str] = None,
    ) -> None:
        """获取所有页数据，增量去重并追加保存。"""
        summary = self.get_summary(findtxt=findtxt, deal_province=deal_province, deal_city=deal_city)
        total_pages = summary["total_pages"]
        logger.info("共 %d 条记录，%d 页", summary["total_records"], total_pages)

        if max_pages:
            total_pages = min(total_pages, max_pages)

        unique_keys = self.read_unique_keys(output_file=output_file)

        last_page = self.read_last_scraped_page(findtxt)
        start_page = last_page + 1

        if start_page > total_pages:
            logger.info("任务提示：该配置下的所有页面（共 %d 页）此前已全部爬取完毕，无需重复执行！", total_pages)
            return

        for page in range(start_page, total_pages + 1):
            logger.info("正在获取第 %d / %d 页...", page, total_pages)
            df = self.get_item_list(page, findtxt, deal_province, deal_city)

            if df.empty:
                logger.info("第 %d 页无数据，跳过。", page)
                continue

            df = df[~df[config.UNIQUE_KEY].astype(str).isin(unique_keys)]

            if not df.empty:
                file_exists = Path(output_file).exists()
                df.to_csv(output_file, mode="a", index=False, header=not file_exists, encoding="utf-8-sig")
                logger.info("从第 %d 页获取 %d 行数据。", page, len(df))
                unique_keys.update(df[config.UNIQUE_KEY].astype(str).tolist())
            else:
                logger.info("第 %d 页没有新数据，跳过保存。", page)

            self.save_task_progress(findtxt, page, total_pages)


    # ------------------------------------------------------------------
    # 详情页
    # ------------------------------------------------------------------

    def get_item_detail(self, item_path: str) -> dict:
        """
        获取指定条目的详情页内容。

        Parameters
        ----------
        item_path : 列表数据中的 url 字段（以 / 开头的相对路径）

        Returns
        -------
        dict with keys:
            formatted  - prettified HTML string
            text       - plain text（换行替换为空格）
            soup       - BeautifulSoup 对象（可继续解析）
        """
        item_path = item_path.replace("/html/a/", "/html/b/")
        if not item_path.startswith("/"):
            item_path = "/" + item_path
        detail_url = f"{config.DETAIL_BASE_URL}{item_path}"
        logger.info("获取详情: %s", detail_url)

        try:
            response = self.session.get(detail_url, timeout=self.timeout)
            response.raise_for_status()
            time.sleep(self.request_interval)
            soup = BeautifulSoup(response.text, "html.parser")
            return {
                "formatted": soup.prettify(),
                "text": soup.get_text().strip().replace("\n", " "),
                "soup": soup,
            }
        except requests.RequestException as e:
            logger.error("详情请求失败 (%s): %s", detail_url, e)
            return {}


    def get_all_item_details(self, df: pd.DataFrame, details_file: str,
                             url_column: str = "url") -> None:
        """
        遍历 DataFrame 中的每一行，获取详情页内容并追加写入 details_file。
        支持断点续爬：已保存过的 id 会直接跳过。
        """
        details_path = Path(details_file)

        scraped_ids: set = set()
        if details_path.exists():
            try:
                existing = pd.read_csv(details_path, encoding="utf-8-sig", usecols=["id"])
                scraped_ids = set(existing["id"].dropna().astype(str))
                logger.info("已加载 %d 条详情记录，后续将跳过。", len(scraped_ids))
            except Exception as e:
                logger.warning("读取已有详情文件失败，将从头开始: %s", e)

        total = len(df)
        for i, (_, row) in enumerate(df.iterrows(), start=1):
            row_id = str(row.get("id", ""))
            if row_id in scraped_ids:
                logger.info("跳过已爬取 [%d / %d]: id=%s", i, total, row_id)
                continue

            detail_url = row.get(url_column)
            if detail_url:
                try:
                    logger.info("获取详情 [%d / %d]: %s", i, total, detail_url)
                    item_detail = self.get_item_detail(detail_url)
                    fullText = item_detail.get("text", "")
                except Exception as e:
                    logger.error("获取详情失败 (%s): %s", detail_url, e)
                    fullText = ""
            else:
                fullText = ""

            row_df = pd.DataFrame([{
                "id": row_id,
                "projectName": row.get("projectName"),
                "fullText": fullText,
            }])
            row_df.to_csv(
                details_file,
                mode="a",
                index=False,
                header=not details_path.exists(),
                encoding="utf-8-sig",
            )
            scraped_ids.add(row_id)
            time.sleep(random.uniform(*config.DETAIL_INTERVAL))


# ----------------------------------------------------------------------
# 主程序入口
# ----------------------------------------------------------------------

if __name__ == "__main__":

    months = config.MONTHS if config.MONTHS else list(range(1, 13))
    total_months = len(months)
    skipped: list[str] = []

    for idx, m in enumerate(months, start=1):
        start_date, end_date = config.get_month_date_range(f"{config.YEAR}-{m:02d}")
        paths = config.get_file_paths(start_date, end_date, config.KEYWORDS)

        logger.info("=" * 60)
        logger.info("[%d / %d] %d年%02d月  (%s ~ %s)",
                    idx, total_months, config.YEAR, m, start_date, end_date)

        pubres = PublicResource(start_date=start_date, end_date=end_date)

        summary = pubres.get_summary(
            findtxt=config.KEYWORDS,
            deal_province=config.DEAL_PROVINCE,
            deal_city=config.DEAL_CITY,
        )
        total_records = summary["total_records"]
        total_pages   = summary["total_pages"]
        logger.info("找到 %d 条记录，共 %d 页", total_records, total_pages)

        if total_pages > 50:
            logger.warning(
                "⚠  页数 %d 超过50页上限，跳过 %s ~ %s，建议按周或按省市拆分后单独运行。",
                total_pages, start_date, end_date,
            )
            skipped.append(f"{config.YEAR}-{m:02d}（{total_pages}页）")
            continue

        if total_records == 0:
            logger.info("无数据，跳过。")
            continue

        pubres.get_all_item_list(
            output_file=paths["output_file"],
            max_pages=config.MAX_PAGES,
            findtxt=config.KEYWORDS,
            deal_province=config.DEAL_PROVINCE,
            deal_city=config.DEAL_CITY,
        )

        all_data = pubres.read_scraped_data(paths["output_file"])
        if not all_data.empty:
            logger.info("列表爬取完成，共 %d 行，开始获取详情...", len(all_data))
            pubres.get_all_item_details(all_data, details_file=paths["details_file"])
        else:
            logger.info("列表为空，跳过详情爬取。")

    logger.info("=" * 60)
    logger.info("全部 %d 个月份处理完毕。", total_months)
    if skipped:
        logger.warning("以下月份因超出50页限制已跳过，请拆分范围后单独运行：%s", "、".join(skipped))

# %%
