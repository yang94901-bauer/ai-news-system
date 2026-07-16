"""微信公众号 API 客户端：token 管理、草稿、发布、客服消息、数据统计。"""
import threading
import time

import requests

from config import WECHAT_APPID, WECHAT_SECRET, WECHAT_THUMB_MEDIA_ID

API = "https://api.weixin.qq.com/cgi-bin"

_token_cache = {"token": "", "expires_at": 0.0}
_token_lock = threading.Lock()


class WeChatError(RuntimeError):
    pass


def _check(data: dict) -> dict:
    if data.get("errcode") not in (None, 0):
        raise WeChatError(f"微信接口错误 {data.get('errcode')}: {data.get('errmsg')}")
    return data


def access_token() -> str:
    with _token_lock:
        if _token_cache["token"] and time.time() < _token_cache["expires_at"]:
            return _token_cache["token"]
        r = requests.get(
            f"{API}/token",
            params={"grant_type": "client_credential", "appid": WECHAT_APPID, "secret": WECHAT_SECRET},
            timeout=15,
        )
        data = _check(r.json())
        _token_cache["token"] = data["access_token"]
        _token_cache["expires_at"] = time.time() + data.get("expires_in", 7200) - 300
        return _token_cache["token"]


def _post(path: str, payload: dict) -> dict:
    r = requests.post(
        f"{API}/{path}",
        params={"access_token": access_token()},
        # 手动序列化，避免中文被转成 \uXXXX
        data=__import__("json").dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        timeout=30,
    )
    return _check(r.json())


def _get(path: str, **params) -> dict:
    params["access_token"] = access_token()
    r = requests.get(f"{API}/{path}", params=params, timeout=30)
    return _check(r.json())


# ---------- 素材 / 草稿 / 发布 ----------

def default_thumb_media_id() -> str:
    """文章封面素材：优先用配置的，否则取素材库第一张图。"""
    if WECHAT_THUMB_MEDIA_ID:
        return WECHAT_THUMB_MEDIA_ID
    data = _post("material/batchget_material", {"type": "image", "offset": 0, "count": 1})
    items = data.get("item", [])
    if not items:
        raise WeChatError("素材库没有图片：请先在公众号后台上传一张封面图，或配置 WECHAT_THUMB_MEDIA_ID")
    return items[0]["media_id"]


def add_draft(title: str, content_html: str, digest: str = "", author: str = "") -> str:
    """新建草稿，返回草稿 media_id。"""
    article = {
        "title": title[:64],
        "author": author[:8] if author else "",
        "digest": digest[:120],
        "content": content_html,
        "thumb_media_id": default_thumb_media_id(),
        "need_open_comment": 1,
        "only_fans_can_comment": 0,
    }
    data = _post("draft/add", {"articles": [article]})
    return data["media_id"]


def publish_draft(media_id: str) -> str:
    """发布草稿（freepublish 走审核后群发到订阅号消息/推送）。返回 publish_id。"""
    data = _post("freepublish/submit", {"media_id": media_id})
    return str(data.get("publish_id", ""))


def publish_status(publish_id: str) -> dict:
    return _post("freepublish/get", {"publish_id": publish_id})


# ---------- 客服消息（48h 窗口内回复粉丝）----------

def send_text(openid: str, text: str) -> None:
    _post("message/custom/send", {"touser": openid, "msgtype": "text", "text": {"content": text}})


# ---------- 数据统计 ----------

def stats_summary() -> dict:
    """昨日粉丝净增/累计 + 近期图文数据，用于日报。接口对新号可能无数据，均容错。"""
    end = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
    out: dict = {"date": end}
    try:
        d = _post("datacube/getusersummary", {"begin_date": end, "end_date": end})
        items = d.get("list", [])
        out["new_user"] = sum(i.get("new_user", 0) for i in items)
        out["cancel_user"] = sum(i.get("cancel_user", 0) for i in items)
    except Exception as e:
        out["user_error"] = str(e)
    try:
        d = _post("datacube/getusercumulate", {"begin_date": end, "end_date": end})
        items = d.get("list", [])
        if items:
            out["cumulate_user"] = items[-1].get("cumulate_user", 0)
    except Exception as e:
        out["cumulate_error"] = str(e)
    try:
        d = _post("datacube/getarticlesummary", {"begin_date": end, "end_date": end})
        arts = [
            {
                "title": i.get("title", ""),
                "read": i.get("int_page_read_count", 0),
                "share": i.get("share_count", 0),
                "add_to_fav": i.get("add_to_fav_count", 0),
            }
            for i in d.get("list", [])
        ]
        arts.sort(key=lambda a: a["read"], reverse=True)
        out["articles"] = arts[:10]
    except Exception as e:
        out["article_error"] = str(e)
    return out
