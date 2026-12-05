# Claude Student Builds: draft form answers

These are drafts. Rewrite them in your own words, especially "How did you build it?", because it should describe what you actually did.

**Title**
Nyaya Saathi: understand legal notices in plain language

**Category**
Social impact (Education also fits)

**How did you build it?** (a few sentences)
Lots of people in India, students included, sign rent agreements or get legal notices and loan recovery letters they can't really understand, and a lawyer costs too much for a first opinion. I built Nyaya Saathi with Claude Code: you upload a PDF or a phone photo and it explains the document in English, Hindi, Hinglish or four other Indian languages. It also pulls out the deadlines and amounts, rates the risky clauses using the exact words from the document, and drafts a reply. It uses the Claude API with PDF and image input and structured outputs, and every quoted clause is checked word for word against the original so people can trust it. I also made it an MCP server so it works inside Claude Desktop and Claude Code, and a Claude Skill for Claude.ai. I chose the problem and the features, tested it on fictional rent, cheque bounce and loan recovery documents, and decided how it should handle trust and safety (quote checks, a not-legal-advice notice and the free NALSA legal aid helpline).

**Which Claude products did you use?**
Claude Code, Claude API, MCP, Skills

**Repo link**
https://github.com/<your-username>/nyaya-saathi

**Photos or video (optional)**
Upload the four screenshots in `docs/screenshots/`. A 60 second screen recording works even better: open the app, pick the rent agreement sample, scroll through the risky clauses and the quote badges, then draft a reply. With your API key running, also upload a document and pick Hindi, which shows the multilingual part best.
