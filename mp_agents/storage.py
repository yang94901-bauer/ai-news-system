"""极简 JSON 存储：草稿、对话上下文、粉丝线索、事件去重。"""
import json
import threading
import time
import uuid
from pathlib import Path

from config import DATA_DIR

_lock = threading.Lock()


def _path(name: str) -> Path:
    return DATA_DIR / f"{name}.json"


def _load(name: str, default):
    p = _path(name)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save(name: str, data) -> None:
    tmp = _path(name).with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(_path(name))


# ---------- 文章草稿 ----------

def save_draft(title: str, digest: str, content_html: str, topic: str = "") -> str:
    with _lock:
        drafts = _load("drafts", {})
        draft_id = time.strftime("%m%d") + "-" + uuid.uuid4().hex[:4]
        drafts[draft_id] = {
            "id": draft_id,
            "title": title,
            "digest": digest,
            "content_html": content_html,
            "topic": topic,
            "status": "draft",  # draft -> pushed(已进公众号草稿箱) -> published
            "wechat_media_id": "",
            "created_at": time.strftime("%Y-%m-%d %H:%M"),
        }
        _save("drafts", drafts)
        return draft_id


def get_draft(draft_id: str):
    return _load("drafts", {}).get(draft_id)


def update_draft(draft_id: str, **fields) -> bool:
    with _lock:
        drafts = _load("drafts", {})
        if draft_id not in drafts:
            return False
        drafts[draft_id].update(fields)
        _save("drafts", drafts)
        return True


def list_drafts(limit: int = 10):
    drafts = list(_load("drafts", {}).values())
    drafts.sort(key=lambda d: d.get("created_at", ""), reverse=True)
    return drafts[:limit]


# ---------- 飞书对话上下文（多轮）----------

def get_conversation(user_id: str):
    return _load("conversations", {}).get(user_id, [])


def save_conversation(user_id: str, messages: list, keep: int = 20) -> None:
    with _lock:
        convs = _load("conversations", {})
        convs[user_id] = messages[-keep:]
        _save("conversations", convs)


def clear_conversation(user_id: str) -> None:
    with _lock:
        convs = _load("conversations", {})
        convs.pop(user_id, None)
        _save("conversations", convs)


# ---------- 粉丝线索（公众号里聊过天的人）----------

def log_lead(openid: str, message: str, reply: str) -> None:
    with _lock:
        leads = _load("leads", {})
        rec = leads.setdefault(openid, {"openid": openid, "first_at": time.strftime("%Y-%m-%d %H:%M"), "messages": []})
        rec["messages"] = (rec["messages"] + [{"at": time.strftime("%m-%d %H:%M"), "q": message[:200], "a": reply[:200]}])[-20:]
        rec["last_at"] = time.strftime("%Y-%m-%d %H:%M")
        _save("leads", leads)


def list_leads(limit: int = 20):
    leads = list(_load("leads", {}).values())
    leads.sort(key=lambda x: x.get("last_at", ""), reverse=True)
    return leads[:limit]


# ---------- 事件去重 ----------

def seen_event(event_id: str) -> bool:
    """返回 True 表示已处理过。同时记录本次事件。"""
    if not event_id:
        return False
    with _lock:
        seen = _load("seen_events", [])
        if event_id in seen:
            return True
        seen.append(event_id)
        _save("seen_events", seen[-500:])
        return False
