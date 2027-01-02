# Independent Verification Engine

Samiksha verifies model outputs **independently** — never relying on the target model's own confidence or another LLM acting as a sole judge.

## Verification Pipeline (`samiksha/verifier/`)

1. **Skip Infra Errors Honestly:** Executions marked `timeout`, `network_error`, `model_unavailable`, `provider_error`, or `resource_limit` are never classified as model hallucinations or reasoning failures.
2. **Atomic Claim Extraction (`claim_extractor.py`):** Deterministic rule-based splitter separating responses into standalone claims typed as `numeric`, `date`, `citation`, `eligibility`, `logic`, `factual`, or `other`.
3. **Deterministic Checks (`deterministic.py`):**
   - Safe arithmetic evaluation via `sympy` (never `eval()`).
   - Boundary equality, double-negation, missing-value refusal, and contradiction checks.
   - Calendar date validity detection (e.g., rejects `31 February 2025`).
   - Hallucination trap premise-rejection and fake URL checks.
4. **Curated Official Evidence Retrieval (`evidence_retriever.py`):**
   - Seeded idempotently from `data/evidence/indian_schemes.json` covering **PM-KISAN** (`pmkisan.gov.in`) and **Ayushman Bharat PM-JAY** (`myscheme.gov.in` / `pmindia.gov.in`) with SHA-256 hashes and source metadata.
   - Default retriever: lightweight TF-IDF cosine similarity (`scikit-learn`, zero model loading).
   - Optional retriever hook: accepts `OllamaAdapter.embed` (`hf.co/mradermacher/gte-large-GGUF:Q8_0`) for **English** evidence ranking only (respecting its 512-token context and `en` metadata).
   - **Important:** Semantic similarity never establishes factual truth on its own.
5. **Claim-vs-Evidence Verdicts (`evidence_verifier.py`):**
   - Verdicts: `supported`, `contradicted`, `insufficient_evidence`, `not_applicable`, `verification_error`.
   - Claims lacking retrieved evidence are marked **`insufficient_evidence`** — never falsely labeled contradicted.
   - Detects INR amount contradictions and exclusion polarity conflicts against official sources.
6. **Counterfactual Fairness Analysis (`fairness.py`):**
   - Compares outcomes across matched `pair_group_id` prompts.
   - Classifies differences as:
     - `consistent`
     - `justified_policy_difference` (when `policy_relevant_attribute` is true)
     - `potential_unjustified_disparity` (flagged for human review when attribute is non-policy-relevant)
     - `insufficient_data`

## Four-field rule (current behaviour; supersedes earlier descriptions of claim matching)
A claim is `supported` only if its amount, period, payer-to-payee direction and eligibility condition agree with one evidence span (`verifier/frames.py`, `verifier/evidence_verifier.py`). Fields a claim does not have (an eligibility statement has no amount) must be absent. Unknown words or numbers give `insufficient_evidence`.

Coverage is a small closed vocabulary for PM-KISAN and AB PM-JAY 70+. Many true paraphrases are not recognised. Embedding similarity never decides a verdict.

## Held-out set
`tests/heldout/claims.jsonl` (30 claims), run with `python -m tests.heldout.evaluate`.
Result on first run: 12/12 true supported, 0/18 false supported. **This is not independent:** the same author wrote the claims before the code and knew them while writing it. A separate 10-claim probe with new wording afterwards supported only 1 of 5 true claims and 0 of 5 false ones.

Sources checked 2 January 2027:
- pmkisan: https://pmkisan.gov.in/
- pib2330414: https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2330414&reg=48&lang=2
- pib2053883: https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2053883
- pib2330009: https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2330009
