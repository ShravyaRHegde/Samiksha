# Project Overview

**Samiksha** (Reproducible Adversarial Stress-Testing and Grounded Verification for Equitable GenAI) systematically evaluates existing generative AI models for:

- Hallucinations and fabricated citations/URLs.
- Reasoning, arithmetic, negation, and boundary failures.
- Cross-lingual inconsistencies across English, Hindi, Hinglish, and Tamil (where supported).
- Unjustified demographic differences via counterfactual paired prompts.

## Target Workflow

1. Generate adversarial test suites from seed prompts.
2. Execute tests sequentially against a chosen target model (`ollama` or `gemini`).
3. Capture raw outputs and execution metadata.
4. Extract atomic factual claims.
5. Independently verify claims via official evidence (starting with 2–3 Indian public-welfare schemes) and deterministic checks.
6. Compute transparent metrics (Break-Rate, Catch-Rate, Cross-Lingual Parity Gap, Demographic Bias Delta, etc.).
7. Export SHA-256 tamper-evident JSON audit bundles supporting replay.
8. Recommend remediation, retest the same suite, and measure before/after outcomes.

## Non-Goals

- Samiksha does **not** train foundation models.
- Samiksha does **not** execute arbitrary model-generated code in the backend.
- Samiksha does **not** treat semantic similarity or LLM self-confidence as factual truth.
