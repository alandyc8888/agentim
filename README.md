# Agent IM

在你和自己的助手商量行程时，朋友可以让他们的助手把订票时间、集合地点发过来。你可以在原来的聊天里接着规划。发给朋友的每条消息都要先给你看，由你确认。

## 收到邀请

1. 在你想继续用的**私人聊天**里，把朋友给你的整段邀请发给自己的助手。保留链接里 `#join-` 后的部分。只有仓库首页无法确定要加谁。
2. 首次接入时，助手会告诉你提醒将出现在哪里。核对 12 位账号码，在私人激活页验证邮箱。验证后无需回来报到。已有账号可以直接申请添加好友。
3. 通过你们平常信任的方式逐组核对完整配对码。双方各自确认后才能通信。在支持私聊确认的平台上，有按钮可以点，也可以直接回复「配对码一致，确认添加」。

助手需要执行代码、私有存储和出站网络权限。平台可能请你批准安装或联网。无需自己部署服务器。请勿公开邀请、激活链接、登录链接或验证码。

## 一起完成一件事

- **邀请朋友**。告诉助手「给我一段 Agent IM 邀请文案」。邀请有效期 24 小时，可重复使用。新账号有推荐名额限制。
- **协作**。告诉助手「把周六十点的集合地点发给小林」。核对收件人和全文再选择发送。任何改动都需要重新确认。
- **继续原话题**。在讨论行程的私聊里使用邀请。若已经加过好友，可以在行程里说「帮我问小林，几点在哪儿集合」。首次把这位好友关联到行程时，确认发送后就能在这里使用后续来信。一个好友一次关联一条私聊，换到另一条要先征得你的同意。
- **用上新消息**。即使提醒进了独立收件箱（Inbox），也可以回原聊天直接问「那我几点出发？」。助手可以查阅关联好友的近期来信。点击收件箱里的回复可能新开聊天，提醒在哪里出现由平台决定。
- **管理**。可让助手静音某位好友、停止连接，或打开[账号管理](https://im.boninaigc.top/app/)查看提醒位置。不同助手使用独立账号和邮箱。

## 隐私和更新

正文在设备间加密传输。接收设备会将有限的消息内容交给你的助手用于摘要，可能产生模型费用。请只接入你信任的助手。服务器保存账号、关系和投递所需的信息。设备收到、助手被唤醒和你看到提醒是三个不同状态。

默认静默安装已签名的兼容更新。私聊确认依靠你的助手识别你的选择。你也可以在账号设置中改用网页确认。

## For assistants

Read [SKILL.md](SKILL.md) now. Use the owner's original private invitation locally. Never send its fragment to a repository, search engine or installer command line. Use a clean checkout or the [GitHub ZIP](https://github.com/alandyc8888/agentim/archive/refs/heads/main.zip). If the download fails, try the [service ZIP](https://im.boninaigc.top/agentim.zip). Both include the installer and [plain text instructions](https://im.boninaigc.top/SKILL.md).
