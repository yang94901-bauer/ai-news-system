"""公众号消息/事件处理：粉丝转化 Agent。

策略：
- 用户关注 -> 立即被动回复欢迎语（带加微钩子）
- 用户发消息 -> 先回 "success"（避免微信 5 秒超时重试），后台用 Claude 生成
  转化话术，通过客服消息发出（48 小时窗口内有效）
"""
import hashlib
import threading
import xml.etree.ElementTree as ET

from config import COMPANY_INTRO, LEAD_MAGNET, SALES_WECHAT, WECHAT_TOKEN
from llm import KNOWLEDGE, ask_fast
import storage
from wechat import client as wx

WELCOME = (
    "你好，欢迎关注！\n\n"
    f"{COMPANY_INTRO}。\n\n"
    "🎁 新关注福利：加微信【{wx}】备注「公众号」，免费领取\n"
    f"{LEAD_MAGNET}\n\n"
    "有任何保函问题直接在这里留言，我会亲自回复；着急出函可以直接加微信，随时在线。"
).format(wx=SALES_WECHAT)

REPLY_SYSTEM = f"""你是一家保函办理服务机构的金牌客服顾问，在微信公众号后台回复粉丝留言。

## 行业知识
{KNOWLEDGE}

## 回复要求
1. 先专业、简洁地解答对方的问题（不超过 200 字），展现专业度，建立信任
2. 涉及报价、费率、具体项目、材料审核时，不给出确切承诺，引导加微信详聊：微信号【{SALES_WECHAT}】，备注「公众号」可免费领取 {LEAD_MAGNET}
3. 每条回复结尾自然带上加微信的引导，但不要生硬刷屏，像真人顾问一样说话
4. 对方如果只是闲聊或发无关内容，礼貌回应并简单介绍我们能做什么
5. 直接输出回复正文，不要任何解释或前缀"""


def verify_signature(signature: str, timestamp: str, nonce: str) -> bool:
    raw = "".join(sorted([WECHAT_TOKEN, timestamp, nonce])).encode()
    return hashlib.sha1(raw).hexdigest() == signature


def _reply_xml(to_user: str, from_user: str, text: str) -> str:
    import time as _t
    return (
        "<xml>"
        f"<ToUserName><![CDATA[{to_user}]]></ToUserName>"
        f"<FromUserName><![CDATA[{from_user}]]></FromUserName>"
        f"<CreateTime>{int(_t.time())}</CreateTime>"
        "<MsgType><![CDATA[text]]></MsgType>"
        f"<Content><![CDATA[{text}]]></Content>"
        "</xml>"
    )


def _async_smart_reply(openid: str, text: str) -> None:
    """后台生成转化话术并通过客服消息发送。"""
    try:
        history = storage._load("leads", {}).get(openid, {}).get("messages", [])[-5:]
        context = "\n".join(f"粉丝：{m['q']}\n我：{m['a']}" for m in history)
        prompt = (f"此前对话：\n{context}\n\n" if context else "") + f"粉丝最新留言：{text}"
        reply = ask_fast(REPLY_SYSTEM, prompt).strip()
        if not reply:
            reply = f"收到！稍后详细回复你。着急的话直接加微信【{SALES_WECHAT}】备注「公众号」，随时在线。"
        wx.send_text(openid, reply[:2000])
        storage.log_lead(openid, text, reply)
    except Exception as e:
        print(f"[wechat] 客服消息发送失败 openid={openid}: {e}")


def handle_message(xml_body: bytes) -> str:
    """处理微信推送的 XML 消息，返回给微信服务器的响应体。"""
    try:
        root = ET.fromstring(xml_body)
    except ET.ParseError:
        return "success"
    get = lambda tag: (root.findtext(tag) or "").strip()
    msg_type = get("MsgType")
    from_user = get("FromUserName")  # 粉丝 openid
    to_user = get("ToUserName")      # 公众号原始 ID

    if msg_type == "event":
        event = get("Event").lower()
        if event == "subscribe":
            storage.log_lead(from_user, "[关注公众号]", "[欢迎语]")
            return _reply_xml(from_user, to_user, WELCOME)
        return "success"

    if msg_type in ("text", "voice"):
        text = get("Content") or get("Recognition")
        if text:
            threading.Thread(target=_async_smart_reply, args=(from_user, text), daemon=True).start()
        return "success"

    if msg_type == "image":
        threading.Thread(
            target=_async_smart_reply,
            args=(from_user, "[粉丝发来一张图片，可能是招标文件或保函相关截图，请引导其加微信发给顾问看]"),
            daemon=True,
        ).start()
        return "success"

    return "success"
