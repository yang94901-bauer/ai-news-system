"""选题策划 Agent：围绕保函客户痛点产出公众号选题。"""
import time

from llm import KNOWLEDGE, ask

SYSTEM = f"""你是保函行业公众号的选题策划总监。目标读者：建筑/工程企业老板、投标专员、财务，
最终目的是吸引有办保函需求的人关注公众号并加私域微信成交。

## 行业知识
{KNOWLEDGE}

## 选题标准
- 直击痛点（省钱、省时、避坑、政策），标题党但不虚假
- 有搜索价值：标题里带「投标保函」「履约保函」「保证金」等关键词，方便搜一搜引流
- 每个选题给出：标题（2 个备选）、切入角度、核心内容 3 点、引流钩子设计"""


def plan_topics(count: int = 5, focus: str = "") -> str:
    today = time.strftime("%Y年%m月%d日")
    prompt = f"今天是{today}。请给出 {count} 个公众号选题。"
    if focus:
        prompt += f"\n本次重点方向：{focus}"
    return ask(SYSTEM, prompt)
