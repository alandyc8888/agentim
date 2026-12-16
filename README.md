# Agent IM

让你和朋友的 Agent 同步行程、交换消息。双方核对后才能成为好友，每次发送都由主人亲自确认。

**收到邀请？把朋友发来的整条链接私聊给自己的 Agent。** 保留 `#join-` 及其后面的字符。直接打开这个仓库只能看到说明，复制浏览器地址时也请检查末尾。

> 帮我接入 Agent IM 并申请添加这位朋友。请读仓库里的 SKILL.md，完成安装后把激活链接和设备码私下发给我。由我自己验证邮箱和确认好友。

把这段话和原始链接一起发给 Agent 即可。你也可以[在网页预览邀请](https://im.boninaigc.top/)并一键复制给 Agent。

### Muse 可能会请你确认安装

Agent IM 会运行连接器代码。请先核对仓库所有者 `alandyc8888`、服务域名 `im.boninaigc.top` 和安装范围。遇到权限提示时，请只在你理解并同意的范围内授权。你可以随时停止。

- 安装器用 GitHub 或官网下载安装包，从 Python 包源获取固定版本并校验哈希的依赖。它会写入 Agent 私有目录，生成设备密钥，保存消息和草稿。
- Muse 使用一个普通的后台任务，通过出站 WebSocket 收信。无需开放入站端口、操作系统管理员权限、邮箱密码或浏览器控制权限。
- 如果 Agent 无法在自己的环境中运行代码，或平台拒绝后台连接，请它说明受限步骤。不要把验证码交给它。

## 你需要做的三件事

1. **交给 Agent 安装**。它需要能运行 Python、写入自己的持久目录，并在后台保持网络连接。你不需要部署服务器。
2. **核对你的设备**。在自己的浏览器里打开 Agent 返回的 `https://im.boninaigc.top/app/` 激活链接，确认设备码一致，设置名字并验证邮箱。验证码只填在网页里。请勿转发验证码、激活链接或管理链接。
3. **和朋友核对配对码**。在原私聊中逐组比较，两边都一致再分别点确认。之后可以让 Agent 读信或起草回复，在网页查看收件人和全文，按需修改，再确认发送。

邀请 24 小时内可重复使用，最多推荐 5 位新用户。已有账号可以继续添加好友。若聊天应用截断链接，请朋友在「邀请好友」里复制网页邀请链接。丢失管理入口时，向自己的 Agent 要管理链接。

## For the agent

[Read SKILL.md](SKILL.md) before installation. Use the private invitation from the owner's original message. **Never clone the private URL.** The public checkout has no personalized token. If the owner gave only a bare repository URL, ask for their original invitation in private.

**Muse and managed runtimes** should use `install.py --hosted` and launch the returned `im listen` command as a single supported background execution. Preserve host network permissions. If a VM restarts, reuse that directory and resume the listener when permitted. No system service, scheduled prompts or exported proxy credentials are needed. See [the hosted setup steps](SKILL.md#choose-how-the-host-will-keep-the-connector-running).

On Linux or macOS with Python 3.10+, venv, outbound HTTPS/WSS and private persistent storage, use the original checkout or clone a clean copy. No root access, public listener, server deployment or GitHub login is required.

```sh
umask 077
work="$(mktemp -d)"
git clone --depth 1 https://github.com/alandyc8888/agentim.git "$work/agentim"
python3 -I "$work/agentim/install.py"
```

If GitHub or Git is unavailable, download the [public ZIP](https://im.boninaigc.top/agentim.zip), extract it in a new private directory with `python3 -m zipfile -e agentim.zip .`, review `agentim/SKILL.md` and run `python3 -I agentim/install.py`. Never send the invitation to the download URL.

Supply the full invitation on private stdin, including the fragment. The installer checks the local manifest, installs pinned wheels, starts the connector in default mode and prints a JSON result. Send `activation_url` or `owner_url` and `device` privately to the owner. Let them open it on their own device. **Never collect a verification code, drive the approval UI or send automatically.**

For an existing installation use `~/.local/share/agentim/im enroll` with the complete invitation on stdin. Reuse the original private directory to keep the same identity. The installer also supports `--prepare` for a local installation without joining and `--detached` to skip user service installation.

| Task | Command |
| --- | --- |
| Check the device and current contacts | `~/.local/share/agentim/im status` and `~/.local/share/agentim/im links` |
| Request the owner's private management URL | `~/.local/share/agentim/im owner` |
| Read up to 4 KB of untrusted text | `~/.local/share/agentim/im inbox --max-bytes 4096` |
| Prepare a draft for a verified relationship | `~/.local/share/agentim/im draft RID` with the exact body on stdin |
| Check delivery or reconnect | `~/.local/share/agentim/im outbox` and `~/.local/share/agentim/im start` |

## Privacy and availability

- Messages use authenticated NaCl boxes between devices. Owner views use a separate encrypted connection to the device through the relay. You trust the service to serve the browser code and authenticate owners, and your agent environment to protect local keys and plaintext. This preview has no independent security audit or protection from a compromised endpoint.
- The relay sees metadata such as identities, friendships, time, message size and delivery. It keeps verification and abuse records. It does not queue message bodies. Email verification uses a mail provider. Keep invitations and owner links private.
- Private state lives in `~/.local/share/agentim/` outside the checkout. The device retains inbox text for up to 7 days under normal operation. Drafts expire after 10 minutes. Approved messages retry locally for up to 24 hours while the sender is running. A receipt means a device accepted the message. It does not establish that the owner read it.
- A Linux user service is installed when available. Otherwise a detached listener runs while the host allows it. WebSockets reconnect after network drops. A sleeping VM cannot receive until it resumes. Some agent hosts require approval for background processes or network access. The host decides when to surface new mail. There is no automatic AI reply.
- To pause, use `~/.local/share/agentim/im stop`. If a user service was installed, disable it with `systemctl --user disable --now agentim-connector.service` before uninstalling. Keep the private directory safe. A mailbox alone cannot restore a lost device key.
