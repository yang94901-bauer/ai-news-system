"""内容创作 Agent：生成公众号文章（HTML 排版 + 私域引流钩子），存入本地草稿。"""
import re

from config import AUTHOR_NAME, COMPANY_INTRO, LEAD_MAGNET, SALES_WECHAT
from llm import KNOWLEDGE, ask
import storage

SYSTEM = f"""你是保函行业公众号的资深主笔「{AUTHOR_NAME}」。读者是建筑/工程企业的老板和投标专员。
写作目的：提供真实干货建立信任，并把读者转化为私域微信好友。

## 行业知识
{KNOWLEDGE}

## 写作要求
1. 总长 1200-1800 字，口语化、有干货、有具体数字和案例场景（案例可虚构但要真实可信，不点名具体银行）
2. 结构：抓人开头（痛点场景）→ 干货主体（小标题分段，多用列表）→ 结尾转化钩子
3. 结尾固定转化模块：介绍「{COMPANY_INTRO}」，引导加微信【{SALES_WECHAT}】备注「公众号」，
   免费领取 {LEAD_MAGNET}，并强调免费咨询、先问不办也没关系
4. 合规：不承诺 100% 出函、不诋毁同行、不出现具体银行负面

## 输出格式（严格遵守）
第一行：TITLE: 文章标题（不超过 30 字）
第二行：DIGEST: 摘要（不超过 100 字，用于公众号文章摘要）
第三行起：正文，使用微信公众号兼容的内联样式 HTML：
- 只用 <p> <h2>(用<p><strong>模拟也可) <strong> <ul><li> <blockquote> 等基础标签
- 段落用 <p style="margin:0 0 16px 0;line-height:1.75;font-size:15px;">
- 小标题用 <p style="margin:24px 0 12px 0;font-size:17px;font-weight:bold;color:#1a73e8;">
- 结尾转化模块外层用 <blockquote style="margin:24px 0 0 0;padding:14px;background:#f5f7fa;border-left:4px solid #1a73e8;font-size:14px;line-height:1.8;">
- 不要 <html><body> 外壳，不要 markdown，不要代码块围栏"""


def write_article(topic: str, extra: str = "") -> dict:
    prompt = f"选题：{topic}"
    if extra:
        prompt += f"\n补充要求：{extra}"
    raw = ask(SYSTEM, prompt, max_tokens=20000)
    return _parse_and_save(raw, topic)


def revise_article(draft_id: str, feedback: str) -> dict | None:
    draft = storage.get_draft(draft_id)
    if not draft:
        return None
    prompt = (
        f"以下是已写好的文章，请按修改意见重写，输出格式不变（TITLE/DIGEST/正文HTML）。\n\n"
        f"修改意见：{feedback}\n\n原标题：{draft['title']}\n原文：\n{draft['content_html']}"
    )
    raw = ask(SYSTEM, prompt, max_tokens=20000)
    parsed = _parse_raw(raw)
    storage.update_draft(draft_id, title=parsed["title"], digest=parsed["digest"],
                         content_html=parsed["content_html"], status="draft", wechat_media_id="")
    parsed["id"] = draft_id
    return parsed


def _parse_raw(raw: str) -> dict:
    raw = raw.strip()
    # 容错：剥掉可能的 markdown 围栏
    raw = re.sub(r"^```(?:html)?\s*|\s*```$", "", raw)
    title_m = re.search(r"TITLE[:：]\s*(.+)", raw)
    digest_m = re.search(r"DIGEST[:：]\s*(.+)", raw)
    title = title_m.group(1).strip() if title_m else raw.splitlines()[0][:30]
    digest = digest_m.group(1).strip() if digest_m else ""
    body = raw
    for m in (digest_m, title_m):
        if m:
            body = body.replace(m.group(0), "", 1)
    return {"title": title[:64], "digest": digest[:120], "content_html": body.strip()}


def _parse_and_save(raw: str, topic: str) -> dict:
    parsed = _parse_raw(raw)
    draft_id = storage.save_draft(parsed["title"], parsed["digest"], parsed["content_html"], topic=topic)
    parsed["id"] = draft_id
    return parsed
