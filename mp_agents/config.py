"""全局配置：全部通过环境变量注入，也支持 .env 文件。"""
import os
from pathlib import Path

# 尝试加载 .env（部署时也可以直接用系统环境变量）
_env_file = Path(__file__).parent / ".env"
if _env_file.exists():
    for line in _env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

# ---- Claude ----
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-4-8")

# ---- 飞书自建应用 ----
FEISHU_APP_ID = os.getenv("FEISHU_APP_ID", "")
FEISHU_APP_SECRET = os.getenv("FEISHU_APP_SECRET", "")
FEISHU_VERIFICATION_TOKEN = os.getenv("FEISHU_VERIFICATION_TOKEN", "")
FEISHU_ENCRYPT_KEY = os.getenv("FEISHU_ENCRYPT_KEY", "")  # 未开启加密可留空
# 日报/提醒默认推送给谁（open_id 或 chat_id）
FEISHU_OWNER_ID = os.getenv("FEISHU_OWNER_ID", "")
FEISHU_OWNER_ID_TYPE = os.getenv("FEISHU_OWNER_ID_TYPE", "open_id")  # open_id / chat_id

# ---- 微信公众号（服务号/订阅号均可，发布需已认证）----
WECHAT_APPID = os.getenv("WECHAT_APPID", "")
WECHAT_SECRET = os.getenv("WECHAT_SECRET", "")
WECHAT_TOKEN = os.getenv("WECHAT_TOKEN", "")  # 服务器配置里的 Token
WECHAT_AES_KEY = os.getenv("WECHAT_AES_KEY", "")  # 明文模式可留空
# 文章封面：公众号永久素材 media_id；留空则自动取素材库第一张图
WECHAT_THUMB_MEDIA_ID = os.getenv("WECHAT_THUMB_MEDIA_ID", "")

# ---- 私域转化设置 ----
SALES_WECHAT = os.getenv("SALES_WECHAT", "你的微信号")  # 引导添加的个人微信号
LEAD_MAGNET = os.getenv("LEAD_MAGNET", "《工程保函避坑手册》+ 最新银行/担保公司费率对照表")
COMPANY_INTRO = os.getenv(
    "COMPANY_INTRO",
    "我们专注投标保函、履约保函、预付款保函、农民工工资保函办理，银行/担保/保险全渠道，最快当天出函",
)
AUTHOR_NAME = os.getenv("AUTHOR_NAME", "保函老兵")

# ---- 定时任务（24小时制，本地时间）----
DAILY_TOPIC_HOUR = int(os.getenv("DAILY_TOPIC_HOUR", "8"))    # 每天几点推送选题建议
DAILY_REPORT_HOUR = int(os.getenv("DAILY_REPORT_HOUR", "21"))  # 每天几点推送数据日报
TIMEZONE_OFFSET = int(os.getenv("TIMEZONE_OFFSET", "8"))       # 相对 UTC 的小时偏移，北京时间为 8

# ---- 服务 ----
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8080"))

DATA_DIR = Path(os.getenv("DATA_DIR", str(Path(__file__).parent / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
