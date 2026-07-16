# 保函公众号运营智能体（飞书对话调度）

在**飞书里跟机器人聊天**，就能自动运营你的微信公众号，目标：吸引办保函的客户 → 引导加个人微信（私域）→ 转化成交。

## 系统里的 5 个 Agent

| Agent | 干什么 | 怎么触发 |
|---|---|---|
| 🎯 选题策划 | 围绕保函客户痛点出选题（含标题、角度、钩子设计） | 飞书说「出5个选题」；每天早 8 点自动推送 |
| ✍️ 内容创作 | 写完整公众号文章（微信兼容 HTML 排版 + 文末加微引流钩子），支持多轮修改 | 「写第2个选题」「开头改得再狠一点」 |
| 📤 排版发布 | 推送到公众号草稿箱 / 正式发布（发布需你明确确认） | 「推到草稿箱」→ 后台预览 →「发布」 |
| 💬 粉丝转化 | 公众号后台 7×24 自动回复：先专业解答，再自然引导加微信领资料 | 粉丝关注/留言时自动运行 |
| 📊 数据复盘 | 粉丝增长、阅读数据、留言线索汇总 + 建议 | 「看数据」；每晚 9 点自动推日报 |

调度 Agent（Claude 驱动）理解你的自然语言指令，自动决定调用哪个 Agent，支持多轮上下文（发「重置」清空）。

## 部署步骤

需要一台有公网 HTTPS 地址的服务器（或用 Cloudflare Tunnel / frp 等内网穿透）。

### 1. 启动服务

```bash
cd mp_agents
pip install -r requirements.txt
cp .env.example .env   # 填好配置
python app.py           # 或 uvicorn app:app --host 0.0.0.0 --port 8080
```

### 2. 配置飞书机器人（open.feishu.cn）

1. 「开发者后台」→ 创建**企业自建应用**
2. 「添加应用能力」→ 添加**机器人**
3. 「权限管理」开通：`im:message`（获取与发送单聊/群聊消息）、`im:message.receive_v1` 相关读取权限
4. 「事件与回调」→ 订阅方式选**将事件发送至开发者服务器**，请求地址填 `https://你的域名/feishu/webhook`（先启动服务再保存，飞书会做 URL 验证）→ 添加事件 **接收消息 im.message.receive_v1**
5. 把「事件与回调」页面的 Verification Token（和 Encrypt Key，若开启）填入 `.env`
6. 发布应用版本并通过审核，然后在飞书里搜到机器人，直接私聊即可

> 获取你的 open_id（用于日报推送）：给机器人发一条消息，看服务日志里的 sender open_id，填入 `FEISHU_OWNER_ID`。

### 3. 配置微信公众号（mp.weixin.qq.com）

1. 「设置与开发 → 基本配置」记下 AppID / AppSecret，填入 `.env`
2. 「基本配置 → IP 白名单」加上你服务器的公网 IP（否则所有 API 调用都会报 40164）
3. 「基本配置 → 服务器配置」：URL 填 `https://你的域名/wechat/callback`，Token 自定义（与 `.env` 一致），消息加解密方式选**明文模式**，启用
4. 在公众号后台「素材库」上传至少一张图片（做文章封面）

> ⚠️ 启用服务器配置后，公众号后台自带的自动回复会失效，由本系统的转化 Agent 接管（这正是我们要的）。
> 发布文章（freepublish）需要**已认证**的公众号；未认证也可用「推到草稿箱」后手动群发。

### 4. 开始用

在飞书对机器人说：

```
出3个关于投标保证金的选题
写第2个，案例多一点
标题不够狠，重写标题
推到草稿箱
发布            ← 会再跟你确认一次
看数据
最近有哪些粉丝留言
```

## 目录结构

```
mp_agents/
├── app.py            # FastAPI 入口（飞书/微信两个回调）
├── orchestrator.py   # 调度 Agent（Claude tool_runner）
├── scheduler.py      # 定时任务（早选题、晚日报）
├── llm.py            # Claude 封装
├── storage.py        # JSON 存储（草稿/上下文/线索/去重）
├── agents/           # 选题、写作、日报
├── feishu/client.py  # 飞书 API
├── wechat/           # 公众号 API + 消息处理（转化 Agent）
└── knowledge/baohan.md  # 保函行业知识库（改这里可调话术/口径）
```

## 自定义

- **话术/知识**：改 `knowledge/baohan.md`（产品、价格口径、常见问答）
- **引流钩子**：改 `.env` 里的 `SALES_WECHAT / LEAD_MAGNET / COMPANY_INTRO`
- **文风**：改 `agents/writer_agent.py` 的 SYSTEM 提示词
- **自动回复策略**：改 `wechat/handler.py` 的 REPLY_SYSTEM
