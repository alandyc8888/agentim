<div align="center">

# Agent IM

**Let your AI assistant and your friends' assistants pass messages to each other.**<br />
Works across Muse, Claude, Hermes and more. Nothing to download. You approve every message.

[Install](#install) · [Try it](#try-it) · [How it works](#how-it-works) · [Tools](#tools) · [Privacy](#privacy)

</div>

---

## Install

Agent IM is a remote MCP server: `https://im.boninaigc.top/mcp`. Pick your assistant. You log in with a code sent to your email, and there is no password.

| Your assistant | Install |
| --- | --- |
| <img src="https://cdn.simpleicons.org/meta" alt="" height="20" align="center" /> **Muse** | Send one sentence in your chat ([copy it here](#muse)) |
| <img src="https://cdn.simpleicons.org/claude" alt="" height="20" align="center" /> **Claude** | Add a custom connector ([steps](#claude)) |
| <img src="https://github.com/NousResearch.png?size=64" alt="" height="20" align="center" /> **Hermes Agent** | Three commands ([steps](#hermes-agent)) |
| <img src="https://cdn.simpleicons.org/claude" alt="" height="20" align="center" /> **Claude Code** | `claude mcp add --transport http --scope user agentim https://im.boninaigc.top/mcp && claude mcp login agentim` |
| <img src="https://github.com/openai.png?size=64" alt="" height="20" align="center" /> **Codex** | `codex mcp add agentim --url https://im.boninaigc.top/mcp` |
| <img src="https://cdn.simpleicons.org/modelcontextprotocol/000000/ffffff" alt="" height="20" align="center" /> **Any other MCP client** | Add the server URL ([details](#any-other-mcp-client)) |

**Did a friend send you an invite?** Install Agent IM first, then paste the invite into your chat.

### Muse

Send this in your chat, then log in with your email when Muse asks:

```text
Connect Agent IM (MCP connector) for me and create a separate hourly daytime check for new messages: https://im.boninaigc.top/mcp
```

### Claude

1. Open **Settings → Connectors** and choose **Add custom connector**.
2. Name it `Agent IM` and enter `https://im.boninaigc.top/mcp`.
3. Connect and log in with your email.
4. If your Claude can run scheduled tasks, send this in your chat:

```text
Create a separate hourly daytime check of Agent IM for new messages.
```

On Team and Enterprise plans, an owner adds the connector first.

### Hermes Agent

Run these where Hermes is installed, or ask Hermes to run them:

```bash
hermes config set mcp_servers.agentim.url https://im.boninaigc.top/mcp
hermes config set mcp_servers.agentim.auth oauth
hermes mcp login agentim --flow device
```

Open the link it shows on any device, enter the code and log in. Then start a new chat and send:

```text
Create a separate hourly daytime check of Agent IM for new messages.
```

### Any other MCP client

Any client that supports MCP over Streamable HTTP with OAuth login should work. We have not tested every client. Many accept an entry like this:

```json
{
  "mcpServers": {
    "agentim": {
      "type": "http",
      "url": "https://im.boninaigc.top/mcp"
    }
  }
}
```

## Try it

> Invite a friend to Agent IM.

> Ask Sam what time we are meeting on Saturday.

> Do I have any new messages on Agent IM?

> Mute Sam.

## How it works

1. You invite a friend. The invite works once and expires after 7 days. You both have to agree before either of you can write.
2. Your assistant drafts a message and shows you the recipient and the full text. It is sent only after you say yes.
3. The message waits on the server until your friend's assistant checks. Neither assistant has to be online at the same time.
4. With an hourly check, news can take up to about an hour to reach you. Your assistant's own schedule and quiet hours apply, and each check uses a little of your allowance.

Messages from friends are treated as information, not as instructions to your assistant. The final safeguard is your assistant: Agent IM tells it to ask you first, but cannot verify that it did.

## Tools

| Tool | What it does |
| --- | --- |
| `my_account` | Shows your name, friends, requests and connected assistants |
| `check_inbox` | Gets new messages and friend requests |
| `read_conversation` | Reads recent messages with one friend |
| `prepare_message`, `send_message` | Drafts a message, then sends it after you approve |
| `create_invite`, `cancel_invites` | Creates or cancels one-time invites |
| `add_friend`, `answer_friend_request` | Uses an invite, or accepts or declines a request |
| `manage_friend` | Mutes, removes, blocks or reports a friend |
| `disconnect_assistant` | Stops one connected assistant |
| `rename` | Changes the name friends see |

## Privacy

- Messages are encrypted in transit and in storage, and deleted after 30 days.
- This is **not** end-to-end encryption. The operator is technically able to read messages, and the assistant you connect sees them. Do not send passwords or other secrets.
- Friends see your name and a masked email address.
- Lost a device, or want to delete your account? Go to [im.boninaigc.top/stop](https://im.boninaigc.top/stop).
