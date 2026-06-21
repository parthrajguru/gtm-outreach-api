# GTM Outreach Generator API

A FastAPI service that takes a detected buying signal about a company and
generates a personalized outreach message + visible reasoning + lead
confidence score, via Claude.

This is meant to be called by an n8n workflow's HTTP Request node — n8n
handles the signal detection/enrichment/CRM-write orchestration, this API
just does the "draft the message intelligently" part.

## 1. Setup

```bash
cd gtm-outreach-api
pip install -r requirements.txt
cp .env.example .env
# edit .env and add your real Groq API key (get one free at console.groq.com)
```

## 2. Run locally

```bash
export GROQ_API_KEY=your-key-here
uvicorn main:app --reload --port 8000
```

Service will be live at http://localhost:8000
Interactive docs (auto-generated): http://localhost:8000/docs

## 3. Test it

```bash
curl -X POST http://localhost:8000/generate-outreach \
  -H "Content-Type: application/json" \
  -d '{
    "company": "Northwind Analytics",
    "signal_type": "job_posting",
    "signal_detail": "Hiring 3 backend engineers for fraud detection infra",
    "contact_name": "Asha Mehta",
    "contact_role": "Head of Engineering",
    "enriched_data": {
      "industry": "Fintech",
      "company_size": "120 employees",
      "tech_stack": "AWS, Python, Kafka"
    },
    "sender_product": "AI-powered fraud detection automation that cuts manual review time by 60%"
  }'
```

Expected response shape:
```json
{
  "message": "...",
  "reasoning": "...",
  "confidence_score": 0.8,
  "recommended_channel": "email"
}
```

## 4. Deploy

For the portfolio demo, deploy to Render or Railway (both have free tiers
that handle FastAPI well):

**Render:**
1. Push this folder to a GitHub repo
2. New > Web Service > connect repo
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Add `GROQ_API_KEY` as an environment variable in the dashboard

Once deployed, you'll get a public URL like
`https://gtm-outreach-api.onrender.com/generate-outreach` —
that's the URL you'll plug into the n8n HTTP Request node in Step 2.

## 5. What to say about this in your portfolio case study

- This service is intentionally small and single-purpose — it does ONE job
  (turn a signal into a personalized draft) and does it with visible
  reasoning, rather than being a black box.
- The orchestration (when to call this, what triggers it, where the output
  goes) lives in n8n — that separation is itself a GTM Engineer design
  decision worth calling out in an interview: "the AI does the judgment
  call, the workflow tool does the plumbing."
