"""调度 Agent：飞书对话入口。

用 Claude tool_runner 编排各专职 Agent —— 在飞书里像跟运营总监说话一样下指令：
「出几个选题」「写第2个」「改得再狠一点」「推到草稿箱」「发布」「今天数据怎么样」。
"""
import re

import anthropic
from anthropic import beta_tool

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL, SALES_WECHAT
from agents import report_agent, topic_agent, writer_agent
import storage
from wechat import client as wx

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else anthropic.Anthropic()

SYSTEM = f"""你是「保函公众号运营总监」，在飞书上辅助老板运营微信公众号，目标是吸引办保函的客户、
引导加私域微信【{SALES_WECHAT}】并转化成交。

你手下有这些能力（工具）：选题策划、写文章、改文章、查草稿、推送到公众号草稿箱、正式发布、数据日报、查看粉丝线索。

## 工作规则
1. 老板的指令可能很随意（如「写一篇讲投标保函的」「发了吧」），自行判断意图并调用对应工具
2. 写完文章后：汇报标题、摘要、开头两段的预览和草稿ID，问是否需要修改或推送到公众号草稿箱
3. push_to_wechat_draft 只是进入公众号草稿箱（可在公众号后台预览，不会群发），老板要求即可执行
4. publish_article 会正式发布触达所有粉丝、每天群发次数有限且不可撤回——必须在老板明确说
   「发布」「群发」等确认词之后才能调用；如果上下文里没有明确确认，先问一句
5. 回复用简洁的中文纯文本（飞书不渲染 markdown），信息密度高，别啰嗦
6. 工具报错时把错误原因和解决办法告诉老板（比如公众号没配置封面图、IP 不在白名单）"""


def _preview(html: str, n: int = 200) -> str:
    text = re.sub(r"<[^>]+>", "", html)
    return re.sub(r"\s+", " ", text).strip()[:n]


@beta_tool
def plan_topics(count: int = 5, focus: str = "") -> str:
    """生成公众号选题建议。

    Args:
        count: 选题数量，默认 5 个。
        focus: 本次重点方向（可选），如“农民工工资保函”“电子保函操作”。
    """
    return topic_agent.plan_topics(count, focus)


@beta_tool
def write_article(topic: str, extra: str = "") -> str:
    """按选题写一篇完整的公众号文章（含引流钩子），保存为本地草稿。

    Args:
        topic: 选题/标题方向。
        extra: 额外写作要求（可选），如篇幅、语气、要包含的案例。
    """
    d = writer_agent.write_article(topic, extra)
    return (
        f"草稿已生成 ✅\n草稿ID：{d['id']}\n标题：{d['title']}\n摘要：{d['digest']}\n"
        f"正文预览：{_preview(d['content_html'])}……"
    )


@beta_tool
def revise_article(draft_id: str, feedback: str) -> str:
    """按修改意见重写某篇本地草稿。

    Args:
        draft_id: 草稿ID。
        feedback: 修改意见。
    """
    d = writer_agent.revise_article(draft_id, feedback)
    if not d:
        return f"找不到草稿 {draft_id}"
    return f"已按意见改好 ✅\n标题：{d['title']}\n摘要：{d['digest']}\n预览：{_preview(d['content_html'])}……"


@beta_tool
def list_drafts() -> str:
    """列出最近的本地文章草稿及状态。"""
    drafts = storage.list_drafts()
    if not drafts:
        return "还没有任何草稿"
    return "\n".join(f"[{d['id']}] {d['title']}（{d['status']}，{d['created_at']}）" for d in drafts)


@beta_tool
def push_to_wechat_draft(draft_id: str) -> str:
    """把本地草稿推送到微信公众号草稿箱（不会群发，可在公众号后台预览）。

    Args:
        draft_id: 草稿ID。
    """
    d = storage.get_draft(draft_id)
    if not d:
        return f"找不到草稿 {draft_id}"
    media_id = wx.add_draft(d["title"], d["content_html"], d["digest"])
    storage.update_draft(draft_id, status="pushed", wechat_media_id=media_id)
    return f"已进入公众号草稿箱 ✅（media_id: {media_id}）。可以在公众号后台预览，确认后再发布。"


@beta_tool
def publish_article(draft_id: str) -> str:
    """正式发布公众号文章（触达全部粉丝，不可撤回）。仅在老板明确确认后调用。

    Args:
        draft_id: 草稿ID（须已推送到公众号草稿箱）。
    """
    d = storage.get_draft(draft_id)
    if not d:
        return f"找不到草稿 {draft_id}"
    media_id = d.get("wechat_media_id")
    if not media_id:
        media_id = wx.add_draft(d["title"], d["content_html"], d["digest"])
        storage.update_draft(draft_id, wechat_media_id=media_id)
    publish_id = wx.publish_draft(media_id)
    storage.update_draft(draft_id, status="published")
    return f"已提交发布 ✅（publish_id: {publish_id}）。微信会做内容审核，几分钟后可在公众号后台确认发布结果。"


@beta_tool
def get_report() -> str:
    """获取公众号数据日报（粉丝增长、文章阅读、私域线索）。"""
    return report_agent.daily_report()


@beta_tool
def list_recent_leads() -> str:
    """查看最近在公众号后台留言的粉丝线索及对话摘要。"""
    leads = storage.list_leads(limit=10)
    if not leads:
        return "暂无留言线索"
    lines = []
    for l in leads:
        last = l["messages"][-1] if l.get("messages") else {}
        lines.append(f"粉丝…{l['openid'][-6:]}（{l.get('last_at','')}）最近问：{last.get('q','')}")
    return "\n".join(lines)


TOOLS = [plan_topics, write_article, revise_article, list_drafts,
         push_to_wechat_draft, publish_article, get_report, list_recent_leads]


def handle_command(user_id: str, text: str) -> str:
    """处理一条飞书指令，返回最终回复文本。"""
    text = text.strip()
    if text in ("/reset", "重置", "清空上下文"):
        storage.clear_conversation(user_id)
        return "上下文已清空，重新开始。"

    history = storage.get_conversation(user_id)
    messages = history + [{"role": "user", "content": text}]

    runner = client.beta.messages.tool_runner(
        model=CLAUDE_MODEL,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        tools=TOOLS,
        messages=messages,
        max_iterations=8,
    )
    final = runner.until_done()
    reply = next((b.text for b in final.content if b.type == "text"), "（已处理）")

    # 只保留纯文本轮次做多轮上下文（工具中间过程不入库）
    storage.save_conversation(user_id, history + [
        {"role": "user", "content": text},
        {"role": "assistant", "content": reply},
    ])
    return reply
