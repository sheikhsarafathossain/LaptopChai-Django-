"""
RAG LLM Recommendation Service with Groq and Intelligent Heuristic Fallback.
Synthesizes verified technical justifications strictly grounded in retrieved laptop specifications.
"""

import os
from typing import List, Dict, Any, Optional
import markdown


DEFAULT_GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def generate_recommendation(
    query: str,
    top_products: List[Dict[str, Any]],
    model_name: Optional[str] = None
) -> str:
    """
    Generate an AI recommendation for the user's inquiry based strictly on retrieved laptops.
    Uses Groq LLM API if key is available; otherwise provides a comprehensive deterministic rationale.
    """
    if not top_products:
        return (
            "<p><strong>No laptop exactly matches the requested specifications.</strong></p>"
            "<p>Try relaxing one of the RAM, storage, GPU, CPU, brand, or price requirements.</p>"
        )

    api_key = os.getenv("GROQ_API_KEY")

    # If Groq API key is present, attempt LLM call
    if api_key and api_key.strip():
        llm_response = _call_groq_llm(query, top_products, api_key.strip(), model_name or DEFAULT_GROQ_MODEL)
        if llm_response:
            return markdown.markdown(llm_response)

    # Fallback heuristic justification engine (zero external dependencies)
    return _generate_rule_based_recommendation(query, top_products)


def _call_groq_llm(
    query: str,
    top_products: List[Dict[str, Any]],
    api_key: str,
    model_name: str
) -> Optional[str]:
    """Call Groq Chat Completions API with the strict hardware expert prompt."""
    try:
        from groq import Groq
        client = Groq(api_key=api_key)

        context = ""
        for idx, p in enumerate(top_products, 1):
            context += (
                f"Device {idx}:\n"
                f"- Model: {p.get('company', '')} {p.get('product', '')}\n"
                f"- Specs: {p.get('cpu', '')}, {p.get('ram', '')}, {p.get('memory', '')}, "
                f"{p.get('gpu', '')}, {p.get('inches', '')}\" {p.get('screen_resolution', '')}\n"
                f"- Price: €{p.get('price_euros', 0)}\n\n"
            )

        prompt = f"""You are a professional Hardware Recommendation Expert.

Answer the user's inquiry based ONLY on the verified retrieved devices below.

Rules:
1. Recommend exactly ONE device.
2. Provide a clear, technical justification.
3. Explain why it best matches the user's workload, portability, or budget.
4. Do NOT hallucinate.
5. Do NOT mention any device outside the retrieved context.

[RETRIEVED DEVICES CONTEXT]
{context}

[USER INQUIRY]
{query}

[RECOMMENDATION & JUSTIFICATION]
"""
        # Try requested model, and fallback to common models if deprecated
        models_to_try = [model_name, "llama-3.3-70b-versatile", "llama-3.1-8b-instant", "openai/gpt-oss-20b"]
        last_error = None

        for m in models_to_try:
            try:
                chat_completion = client.chat.completions.create(
                    messages=[{"role": "user", "content": prompt}],
                    model=m,
                    temperature=0.2,
                    max_tokens=600
                )
                return chat_completion.choices[0].message.content
            except Exception as e:
                last_error = e
                continue

        print(f"[LLMService] Groq API warning: {last_error}. Using fallback rationale.")
        return None
    except Exception as e:
        print(f"[LLMService] Groq client error: {e}")
        return None


def _generate_rule_based_recommendation(
    query: str,
    top_products: List[Dict[str, Any]]
) -> str:
    """Generate clean, shopper-friendly recommendation summary."""
    top_p = top_products[0]
    company = top_p.get("company", "")
    product = top_p.get("product", "")
    type_name = top_p.get("type_name", "Notebook")
    cpu = top_p.get("cpu", "High Performance Processor")
    ram = top_p.get("ram", "RAM")
    storage = top_p.get("memory", "Storage")
    gpu = top_p.get("gpu", "Graphics")
    display = f"{top_p.get('inches', '')}\" {top_p.get('screen_resolution', '')}"
    price = top_p.get("price_euros", 0)

    html = f"""
    <div class="rec-top-row">
        <span class="rec-pick-tag">Best Match for Your Search</span>
        <span class="rec-price-tag">€{price}</span>
    </div>
    <h3 class="rec-model-title">{company} {product}</h3>
    <p class="rec-lead">
        This {type_name.lower()} stands out for <em>"{query}"</em> — combining {cpu}, {ram} memory, and {storage} storage with {gpu} graphics on a {display} display.
    </p>
    """
    return html

