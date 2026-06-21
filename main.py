"""
GTM Signal-Based Outreach Generator
-------------------------------------
A small FastAPI service that takes a detected "buying signal" about a company
(e.g. a funding round, a job posting, a tech stack change) plus enriched company
data, and asks an LLM to draft a personalized outreach message AND explain its
reasoning. The reasoning field is what makes this explainable rather than a
black box -- that's the whole point of this project.

This service is meant to be called from an n8n workflow via an HTTP Request node.
"""

import os
import json
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
import httpx

app = FastAPI(title="GTM Outreach Generator")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"


# ---------- Request / Response schemas ----------

class EnrichedData(BaseModel):
    industry: Optional[str] = None
    company_size: Optional[str] = None
    tech_stack: Optional[str] = None
    location: Optional[str] = None


class OutreachRequest(BaseModel):
    company: str = Field(..., description="Company name")
    signal_type: str = Field(..., description="e.g. 'funding', 'job_posting', 'tech_stack_change'")
    signal_detail: str = Field(..., description="Raw detail of the signal, e.g. 'Raised $8M Series A' or 'Hiring 3 backend engineers'")
    contact_name: Optional[str] = Field(None, description="Name of the person you're reaching out to, if known")
    contact_role: Optional[str] = Field(None, description="Role of the contact, e.g. 'Head of Engineering'")
    enriched_data: Optional[EnrichedData] = None
    sender_product: str = Field(..., description="Short description of what you're selling / offering")


class OutreachResponse(BaseModel):
    message: str
    reasoning: str
    confidence_score: float
    recommended_channel: str


# ---------- Prompt construction ----------

def build_prompt(req: OutreachRequest) -> str:
    enriched_str = "None provided"
    if req.enriched_data:
        parts = []
        if req.enriched_data.industry:
            parts.append(f"Industry: {req.enriched_data.industry}")
        if req.enriched_data.company_size:
            parts.append(f"Company size: {req.enriched_data.company_size}")
        if req.enriched_data.tech_stack:
            parts.append(f"Tech stack: {req.enriched_data.tech_stack}")
        if req.enriched_data.location:
            parts.append(f"Location: {req.enriched_data.location}")
        if parts:
            enriched_str = ", ".join(parts)

    contact_str = "Unknown contact"
    if req.contact_name:
        contact_str = req.contact_name
        if req.contact_role:
            contact_str += f" ({req.contact_role})"

    return f"""You are a sales development assistant helping draft a short, highly personalized
cold outreach message based on a detected buying signal.

Company: {req.company}
Contact: {contact_str}
Signal type: {req.signal_type}
Signal detail: {req.signal_detail}
Enriched company data: {enriched_str}
What the sender offers: {req.sender_product}

Write a short outreach message (under 80 words) that:
- References the specific signal naturally, not as a generic opener
- Connects the signal to a plausible pain point the sender's product addresses
- Has a soft, low-pressure call to action (e.g. "worth a quick chat?")
- Does NOT sound like a template -- avoid phrases like "I noticed that" or "I hope this finds you well"

Then explain your reasoning: why you framed the message this way, and what about
the signal made you choose that angle.

Also give a confidence_score between 0 and 1 for how strong a fit this lead is,
and a recommended_channel ("email" or "linkedin").

Respond ONLY with valid JSON, no preamble, no markdown fences, in this exact shape:
{{
  "message": "...",
  "reasoning": "...",
  "confidence_score": 0.0,
  "recommended_channel": "email"
}}
"""


# ---------- Endpoint ----------

@app.post("/generate-outreach", response_model=OutreachResponse)
async def generate_outreach(req: OutreachRequest):
    if not GROQ_API_KEY:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not set on server")

    prompt = build_prompt(req)

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(
                GROQ_API_URL,
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": GROQ_MODEL,
                    "max_tokens": 500,
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=502, detail=f"LLM call failed: {e.response.text}")
        except httpx.RequestError as e:
            raise HTTPException(status_code=502, detail=f"LLM call failed: {str(e)}")

    data = resp.json()
    text = data["choices"][0]["message"]["content"]
    text_clean = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        parsed = json.loads(text_clean)
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail=f"Could not parse LLM response as JSON: {text}")

    return OutreachResponse(**parsed)


@app.get("/health")
async def health():
    return {"status": "ok"}
