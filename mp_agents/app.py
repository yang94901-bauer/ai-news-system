"""Web 服务入口：
- POST /feishu/webhook   飞书事件订阅（机器人收消息 → 调度 Agent）
- GET/POST /wechat/callback  微信公众号服务器配置（验证 + 消息/事件）
"""
import json
import re
import threading

from fastapi import FastAPI, Query, Request
from fastapi.responses import PlainTextResponse

from config import FEISHU_ENCRYPT_KEY, FEISHU_VERIFICATION_TOKEN, HOST, PORT
import scheduler
import storage
from wechat import handler as wx_handler

app = FastAPI(title="保函公众号运营智能体")


@app.on_event("startup")
def _startup():
    scheduler.start()


@app.get("/")
def health():
    return {"ok": True, "service": "mp-agents"}


# ---------------- 微信公众号 ----------------

@app.get("/wechat/callback")
def wechat_verify(signature: str = Query(""), timestamp: str = Query(""),
                  nonce: str = Query(""), echostr: str = Query("")):
    if wx_handler.verify_signature(signature, timestamp, nonce):
        return PlainTextResponse(echostr)
    return PlainTextResponse("forbidden", status_code=403)


@app.post("/wechat/callback")
async def wechat_message(request: Request, signature: str = Query(""),
                         timestamp: str = Query(""), nonce: str = Query("")):
    if not wx_handler.verify_signature(signature, timestamp, nonce):
        return PlainTextResponse("forbidden", status_code=403)
    body = await request.body()
    return PlainTextResponse(wx_handler.handle_message(body), media_type="application/xml")


# ---------------- 飞书 ----------------

def _feishu_process(event: dict) -> None:
    """后台处理一条飞书消息事件。"""
    from feishu import client as fs
    import orchestrator

    message = event.get("message", {})
    msg_type = message.get("message_type")
    message_id = message.get("message_id", "")
    sender_id = event.get("sender", {}).get("sender_id", {}).get("open_id", "")

    if msg_type != "text":
        fs.reply_message(message_id, "目前只支持文本指令。试试：出3个选题 / 写一篇讲投标保函省钱的文章 / 看数据")
        return
    try:
        text = json.loads(message.get("content", "{}")).get("text", "")
    except json.JSONDecodeError:
        text = ""
    text = re.sub(r"@_user_\d+\s*", "", text).strip()  # 去掉 @机器人
    if not text:
        return
    try:
        reply = orchestrator.handle_command(sender_id or "default", text)
    except Exception as e:
        reply = f"处理出错了：{e}"
    fs.reply_message(message_id, reply)


@app.post("/feishu/webhook")
async def feishu_webhook(request: Request):
    payload = await request.json()

    # 加密模式：先解密
    if "encrypt" in payload:
        if not FEISHU_ENCRYPT_KEY:
            return {"error": "收到加密事件但未配置 FEISHU_ENCRYPT_KEY"}
        from feishu import client as fs
        payload = fs.decrypt_event(payload["encrypt"])

    # URL 验证（首次配置回调地址时）
    if payload.get("type") == "url_verification":
        return {"challenge": payload.get("challenge", "")}

    header = payload.get("header", {})
    # 校验 verification token（配置了才校验）
    token = header.get("token") or payload.get("token", "")
    if FEISHU_VERIFICATION_TOKEN and token != FEISHU_VERIFICATION_TOKEN:
        return PlainTextResponse("forbidden", status_code=403)

    # 事件去重（飞书超时会重推）
    if storage.seen_event(header.get("event_id", "")):
        return {"code": 0}

    if header.get("event_type") == "im.message.receive_v1":
        # 立即响应，后台处理（避免飞书 3 秒超时重试）
        threading.Thread(target=_feishu_process, args=(payload.get("event", {}),), daemon=True).start()

    return {"code": 0}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
