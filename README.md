# ⚖️ Nyaya Saathi (न्याय साथी)

**Understand legal notices and agreements in plain language, in your own language.**

Millions of people in India sign rent agreements, get cheque bounce notices or receive threatening loan recovery letters without understanding them. Lawyers are expensive, and the documents are written in dense legal English. Nyaya Saathi lets anyone upload a PDF or a phone photo of the document and get:

- **A plain-language explanation** in English, Hindi, Hinglish, Bengali, Tamil, Telugu or Marathi
- **Deadlines and amounts**, with how urgent it is (act today, act this week, no rush)
- **Risky clauses**, rated high, medium or low, each with the **exact words** from the document and what to do about them
- **A quote check**: every quoted clause is matched word for word against the document, so you can trust that Claude didn't make it up
- **Follow-up questions** about the document in a chat
- **A reply draft**: a polite, firm letter you can edit and send

It is also available as an **MCP server** (use it inside Claude Desktop or Claude Code), a **Claude Skill** (use it in Claude.ai) and a **command line tool**.

> Nyaya Saathi is not a lawyer and does not give legal advice. For serious matters it points people to a lawyer or to free legal aid from the District Legal Services Authority (NALSA helpline **15100**).

| Upload | Plain-language summary | Risky clauses with checked quotes | Reply draft |
|---|---|---|---|
| ![Home](docs/screenshots/1-home.png) | ![Summary](docs/screenshots/2-summary.png) | ![Risky clauses](docs/screenshots/3-risky-clauses.png) | ![Reply](docs/screenshots/4-reply.png) |

---

## Quick start

You need Python 3.10 or newer.

```bash
git clone https://github.com/<your-username>/nyaya-saathi.git
cd nyaya-saathi
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Try it without an API key (demo mode)

```bash
NYAYA_DEMO_MODE=1 uvicorn app:app        # Windows PowerShell: $env:NYAYA_DEMO_MODE=1; uvicorn app:app
```

Open http://localhost:8000, pick **Try a sample**, and click **Explain this document**. Demo mode shows pre-written example results for the three fictional sample documents, so you can see the whole interface. Follow-up questions and personalised replies need an API key.

### Run it for real

Sign in to the Claude API with `ant auth login` (no key to copy), or create an API key at [platform.claude.com](https://platform.claude.com) and set it:

```bash
export ANTHROPIC_API_KEY=sk-ant-...   # Windows PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
uvicorn app:app
```

Now you can upload your own PDFs and photos, ask questions and draft replies.

---

## Use it inside Claude (MCP server)

The MCP server gives Claude two tools, `decode_legal_document` and `draft_reply_letter`, which take a file path or pasted text.

**Claude Code**

```bash
claude mcp add nyaya-saathi -- /full/path/to/nyaya-saathi/.venv/bin/python /full/path/to/nyaya-saathi/mcp_server.py
```

**Claude Desktop**: add this to `claude_desktop_config.json` (Settings → Developer → Edit Config):

```json
{
  "mcpServers": {
    "nyaya-saathi": {
      "command": "/full/path/to/nyaya-saathi/.venv/bin/python",
      "args": ["/full/path/to/nyaya-saathi/mcp_server.py"],
      "env": { "ANTHROPIC_API_KEY": "sk-ant-..." }
    }
  }
}
```

Then ask: *"Explain the notice at ~/Downloads/notice.pdf in Hindi and tell me what to do first."*

## Use it in Claude.ai (Skill)

The folder [`skills/legal-notice-decoder`](skills/legal-notice-decoder) is a Claude Skill. Zip that folder and upload it in Claude.ai under **Settings → Capabilities → Skills**. Claude will then follow the same method (plain language, exact quotes, deadlines, Indian clause checklist, reply template) whenever you share a legal document in a chat. No server needed.

## Command line

```bash
python -m nyaya samples/cheque_bounce_notice.txt --lang hi
python -m nyaya notice.pdf --reply "I already paid Rs 1,00,000 in October"
python -m nyaya agreement.jpg --json > analysis.json
```

---

## How it works

```
 PDF / photo / text
        │
        ▼
 ┌────────────────────┐   structured output (JSON schema from Pydantic)
 │  Claude API         │──────────────────────────────────────────────┐
 │  claude-opus-5-5    │   • PDF + vision input                       │
 │  adaptive thinking  │   • prompt caching on the document           │
 └────────────────────┘   • server-side fallback on refusals         ▼
                                                        DocumentAnalysis
                                                               │
                         quote check (every quote must be in the document)
                                                               │
            ┌──────────────────────┬───────────────────────────┼─────────────────┐
            ▼                      ▼                           ▼                 ▼
       Web app (FastAPI)     MCP server               Claude Skill          CLI
```

- **`nyaya/schema.py`**: the `DocumentAnalysis` shape (summary, urgency, dates, money, risk flags with quotes, options, next steps, lawyer questions). It is sent to the Claude API as a JSON schema, so every answer has exactly this structure.
- **`nyaya/decoder.py`**: builds the request (PDF, image or text document block), calls Claude with streaming, checks for refusals, verifies quotes, and renders Markdown.
- **`nyaya/prompts.py`**: the system prompts, written for a reader who is not a lawyer and may be scared.
- **`app.py`** and **`static/`**: the web app. Documents are kept in memory only, never written to disk.
- **`mcp_server.py`**: the MCP server.
- **`skills/legal-notice-decoder/`**: the Claude Skill, with a checklist of risky clauses common in Indian rent agreements, legal notices, loan letters and job offers.
- **`samples/`**: three fictional documents (a one-sided Bengaluru rent agreement, a Section 138 cheque bounce notice, and an education loan recovery letter with unfair threats) and their example results.

### Why the quote check matters

A tool like this is only useful if people can trust it. Claude is asked to copy the exact words of every risky clause. Nyaya Saathi then searches the document for those words and shows **✓ Quote found in document** or **⚠ Check this quote** next to each one. For scanned PDFs and photos the check is skipped and the badge says so.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use a fake Claude client, so they run without an API key.

## Built with

- **Claude Code**: used to design, write and test the whole project
- **Claude API**: PDF and image understanding, structured outputs, adaptive thinking, prompt caching, streaming and server-side refusal fallback, with `claude-opus-5-5`
- **MCP**: the Model Context Protocol server in `mcp_server.py`
- **Agent Skills**: the `legal-notice-decoder` Skill

## Limitations

- Not legal advice. Laws differ between states and change over time.
- Very long or blurry scans may be read incompletely. The app lists anything it could not read under "Missing or unclear".
- Documents are sent to the Claude API for analysis. Don't upload anything you are not comfortable sharing with an online service.

## Licence

MIT. See [LICENSE](LICENSE).
