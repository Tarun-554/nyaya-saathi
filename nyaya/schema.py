"""The structured result Claude returns for every document.

These Pydantic models are passed to the Claude API as a JSON schema
(structured outputs), so every answer comes back in exactly this shape and
the web app, the MCP server and the CLI can all render it the same way.
"""

from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field

Severity = Literal["high", "medium", "low"]
Urgency = Literal["act_today", "act_this_week", "no_rush"]


class Party(BaseModel):
    name: str = Field(description="Person or organisation as written in the document")
    role: str = Field(description="Their role in plain words, e.g. 'landlord', 'the bank', 'you'")


class KeyDate(BaseModel):
    date: str = Field(description="The date as written, or a computed date with how it was computed")
    what_happens: str = Field(description="What this date means for the reader")
    is_deadline: bool = Field(description="True if the reader must act by this date")


class MoneyItem(BaseModel):
    amount: str = Field(description="Amount with currency, e.g. 'Rs 45,000'")
    what_for: str = Field(description="What the money is for, in plain words")


class RiskFlag(BaseModel):
    title: str = Field(description="Short name for the issue, under 8 words")
    quote: str = Field(description="Exact words copied from the document that this flag is about")
    severity: Severity
    explanation: str = Field(description="What the clause means, in plain words a 15 year old understands")
    why_it_matters: str = Field(description="The concrete consequence for the reader")
    what_to_do: str = Field(description="A practical suggestion, such as asking for a change")


class LawMentioned(BaseModel):
    name: str = Field(description="Law or section as cited, e.g. 'Section 138, Negotiable Instruments Act, 1881'")
    plain_meaning: str = Field(description="What it is about, in one or two plain sentences")


class NextStep(BaseModel):
    step: str
    by_when: str = Field(description="A date, or 'as soon as possible', or 'before signing'")


class DocumentAnalysis(BaseModel):
    document_type: str = Field(description="e.g. 'Rent agreement', 'Cheque bounce legal notice', 'Bank loan recall notice'")
    one_line: str = Field(description="One sentence: what this document is and what it wants from the reader")
    plain_summary: str = Field(description="4 to 6 short sentences in plain language")
    urgency: Urgency
    urgency_reason: str
    parties: List[Party]
    key_dates: List[KeyDate]
    money: List[MoneyItem]
    what_they_want: List[str] = Field(description="Each demand or obligation placed on the reader")
    risk_flags: List[RiskFlag] = Field(description="Clauses that are unfair, unusual, one-sided or risky for the reader, most serious first")
    laws_mentioned: List[LawMentioned]
    your_options: List[str] = Field(description="Realistic options the reader has, including doing nothing and its consequence")
    next_steps: List[NextStep]
    questions_for_a_lawyer: List[str]
    missing_or_unclear: List[str] = Field(description="Things the document leaves out or that could not be read")


class ReplyDraft(BaseModel):
    subject: str
    body: str = Field(description="The full reply letter, ready to edit and send")
    notes_for_you: List[str] = Field(description="Things the reader must check or fill in before sending")
