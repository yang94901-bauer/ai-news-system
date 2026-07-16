"""定时任务：每天早上推选题建议、晚上推数据日报到飞书。"""
import threading
import time
from datetime import datetime, timedelta, timezone

from config import DAILY_REPORT_HOUR, DAILY_TOPIC_HOUR, FEISHU_OWNER_ID, FEISHU_OWNER_ID_TYPE, TIMEZONE_OFFSET

_TZ = timezone(timedelta(hours=TIMEZONE_OFFSET))
_done: set[str] = set()  # 记录 "YYYY-MM-DD:task" 防止重复触发


def _now():
    return datetime.now(_TZ)


def _push(text: str) -> None:
    if not FEISHU_OWNER_ID:
        print("[scheduler] 未配置 FEISHU_OWNER_ID，跳过推送")
        return
    from feishu import client as fs
    fs.send_text(FEISHU_OWNER_ID, text, receive_id_type=FEISHU_OWNER_ID_TYPE)


def _run_topic():
    from agents import topic_agent
    _push("☀️ 早上好，今日选题建议：\n\n" + topic_agent.plan_topics(3))


def _run_report():
    from agents import report_agent
    _push("🌙 今日公众号数据日报：\n\n" + report_agent.daily_report())


def _loop():
    while True:
        try:
            now = _now()
            key_prefix = now.strftime("%Y-%m-%d")
            jobs = [(DAILY_TOPIC_HOUR, "topic", _run_topic), (DAILY_REPORT_HOUR, "report", _run_report)]
            for hour, name, fn in jobs:
                key = f"{key_prefix}:{name}"
                if now.hour == hour and key not in _done:
                    _done.add(key)
                    threading.Thread(target=_safe, args=(fn, name), daemon=True).start()
            # 清理旧记录
            if len(_done) > 50:
                _done.intersection_update({k for k in _done if k.startswith(key_prefix)})
        except Exception as e:
            print(f"[scheduler] 循环异常: {e}")
        time.sleep(60)


def _safe(fn, name):
    try:
        fn()
        print(f"[scheduler] {name} 完成")
    except Exception as e:
        print(f"[scheduler] {name} 失败: {e}")


def start() -> None:
    threading.Thread(target=_loop, daemon=True).start()
    print(f"[scheduler] 已启动：每天 {DAILY_TOPIC_HOUR}:00 推选题、{DAILY_REPORT_HOUR}:00 推日报（UTC+{TIMEZONE_OFFSET}）")
