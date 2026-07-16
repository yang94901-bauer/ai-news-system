"""数据复盘 Agent：拉公众号数据 + 私域线索，生成日报文本。"""
import json

from llm import ask_fast
import storage
from wechat import client as wx

SYSTEM = """你是公众号运营数据分析师。根据给出的原始数据写一份简短的中文日报（纯文本，不用 markdown 符号）：
1. 关键数字：净增粉丝、取关、累计粉丝、文章阅读（若有）
2. 私域转化：后台留言线索数量，值得跟进的线索（有具体业务问题的优先）
3. 一句话建议（明天做什么）
如果某些数据缺失（新号常见），直接说明即可，不要编造。控制在 300 字以内。"""


def daily_report() -> str:
    try:
        stats = wx.stats_summary()
    except Exception as e:
        stats = {"error": f"公众号数据拉取失败：{e}"}
    leads = storage.list_leads(limit=10)
    lead_brief = [
        {"openid": l["openid"][-6:], "last_at": l.get("last_at", ""), "last_q": (l["messages"][-1]["q"] if l.get("messages") else "")}
        for l in leads
    ]
    raw = json.dumps({"wechat_stats": stats, "recent_leads": lead_brief}, ensure_ascii=False)
    return ask_fast(SYSTEM, f"原始数据：\n{raw}")
