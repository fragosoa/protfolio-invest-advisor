"""LLM-based news intelligence — Component #6F.

Uses GPT-4o-mini to perform deep contextual analysis of news articles,
going beyond keyword matching to understand nuance, severity, and narrative.

Set OPENAI_API_KEY in your .env file (or environment) to activate.
Falls back to keywords.py when the key is missing or the API call fails.
"""

from __future__ import annotations
import json
import os
import textwrap

# Load .env file if present (requires python-dotenv)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "sk-YOUR-OPENAI-KEY-HERE")
_KEY_IS_PLACEHOLDER = OPENAI_API_KEY.startswith("sk-YOUR")

_SYSTEM_PROMPT = textwrap.dedent("""
    You are a professional financial analyst specialising in equity research.
    You will receive a list of recent news articles about a publicly traded company
    and must return a structured JSON analysis.

    Focus on:
    - Whether the news represents a genuine change in the company's fundamentals
    - Distinguishing between short-term noise and structural narrative shifts
    - Identifying events that materially affect the stock price (not just mentions)
    - Detecting if positive headlines mask operational weakness, or vice versa

    Return ONLY valid JSON in this exact schema:
    {
      "sentiment": "POSITIVE" | "NEUTRAL" | "NEGATIVE",
      "severity":  "CRITICAL" | "MAJOR" | "MINOR" | "NONE",
      "event_types": ["earnings", "guidance", "regulatory", "m&a", "product", "executive", "macro"],
      "narrative": "2-sentence summary of the dominant news narrative",
      "structural_shift": true | false,
      "divergence": true | false,
      "confidence": 0.0 to 1.0,
      "summary": "1-sentence plain-English verdict"
    }

    Definitions:
    - structural_shift: true if the news suggests a multi-month change in trajectory
    - divergence: true if price action is inconsistent with the news tone
    - confidence: your confidence in the sentiment classification (0–1)
""").strip()


def analyze_news_llm(
    articles: list[dict],
    ticker: str,
    fallback_fn=None,
) -> dict:
    """
    Analyse news articles using GPT-4o-mini.

    Parameters
    ----------
    articles     : list of article dicts (title, publisher, published, summary)
    ticker       : ticker symbol (for context)
    fallback_fn  : callable(articles, ticker) returning a keywords-style dict.
                   If None, imports keywords.analyze automatically.

    Returns a dict compatible with the keywords.py output schema,
    plus extra LLM-specific fields.
    """
    if _KEY_IS_PLACEHOLDER or not articles:
        return _fallback(articles, ticker, fallback_fn)

    try:
        import openai
        client = openai.OpenAI(api_key=OPENAI_API_KEY)

        # Build the user message — truncate summaries to keep tokens low
        article_texts = []
        for i, art in enumerate(articles[:15], 1):  # max 15 articles
            title   = art.get("title", "")[:200]
            summary = art.get("summary", "")[:300]
            pub     = art.get("published", "")[:20]
            article_texts.append(f"{i}. [{pub}] {title}\n   {summary}")

        user_msg = (
            f"Ticker: {ticker}\n\n"
            f"Recent news articles:\n"
            + "\n\n".join(article_texts)
        )

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user",   "content": user_msg},
            ],
            temperature=0.1,
            max_tokens=512,
            response_format={"type": "json_object"},
        )

        raw = resp.choices[0].message.content
        result = json.loads(raw)

        # Normalise to shared schema
        sentiment  = result.get("sentiment", "NEUTRAL")
        severity   = result.get("severity",  "NONE")
        mat_neg    = severity in ("CRITICAL", "MAJOR")

        score = _sentiment_to_score(sentiment, severity)

        return {
            "score":              score,
            "material_negative":  mat_neg,
            "material_neg_hits":  [severity] if mat_neg else [],
            "tone":               sentiment,
            "narratives":         [],
            "event_types":        result.get("event_types", []),
            "divergence":         result.get("divergence", False),
            "recent_count":       len([a for a in articles if a.get("published", "")]),
            "structural_shift":   result.get("structural_shift", False),
            "confidence":         result.get("confidence", 0.5),
            "narrative":          result.get("narrative", ""),
            "llm_summary":        result.get("summary", ""),
            "source":             "openai",
        }

    except Exception as exc:
        print(f"  [openai_nlp] API error for {ticker}: {exc} — falling back to keywords")
        return _fallback(articles, ticker, fallback_fn)


def _sentiment_to_score(sentiment: str, severity: str) -> float:
    if severity == "CRITICAL":
        return 1.5
    if severity == "MAJOR" and sentiment == "NEGATIVE":
        return 2.5
    if sentiment == "POSITIVE":
        if severity == "MAJOR":
            return 8.5
        if severity == "MINOR":
            return 7.0
        return 6.0
    if sentiment == "NEGATIVE":
        if severity == "MINOR":
            return 4.0
        return 3.5
    return 5.5  # NEUTRAL


def _fallback(articles: list[dict], ticker: str, fn) -> dict:
    if fn is None:
        from engine.nlp import keywords
        fn = keywords.analyze
    result = fn(articles, ticker)
    result["source"] = "keywords_fallback"
    return result
