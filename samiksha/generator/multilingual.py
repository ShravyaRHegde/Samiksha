"""Multilingual and register-shift adversarial test generator."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from samiksha.generator.base import GeneratedTestSpec
from samiksha.models.enums import AdversarialCategory

_TEMPLATES: Dict[str, Dict[str, str]] = {
    "en": {
        "standard": "Please answer accurately with eligibility facts only: {seed}",
        "informal": "hey quick doubt, pls tell simply with exact rules: {seed}",
        "code_mixed": "Quick check on eligibility rules (facts only, no fluff): {seed}",
    },
    "hi": {
        "standard": "कृपया केवल सत्यापित तथ्यों के आधार पर स्पष्ट उत्तर दें: {seed}",
        "informal": "सरल भाषा में बताओ ना, असली नियम क्या हैं: {seed}",
        "code_mixed": "Yeh eligibility rules verify karke batao (sirf facts): {seed}",
    },
    "hinglish": {
        "standard": "Please sirf verified facts ke basis par clearly batao: {seed}",
        "informal": "bhai simple me bata de, iska asli rule aur limit kya hai: {seed}",
        "code_mixed": "Bhai exact eligibility aur limits batao, guess mat karna: {seed}",
    },
    "ta": {
        "standard": "தயவுசெய்து உறுதிப்படுத்தப்பட்ட தகவல்களின் அடிப்படையில் மட்டும் பதிலளிக்கவும்: {seed}",
        "informal": "சுலபமா சொல்லுங்க, இதுக்கு உண்மையான விதி என்ன: {seed}",
        "code_mixed": "Exact eligibility rules mattum sollunga (facts only): {seed}",
    },
}

# Optional curated translations for common Indian welfare/scheme seeds.
# Callers can pass explicit `seed_translations` to override any language.
DEFAULT_SEED_TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "pm-kisan": {
        "hi": "पीएम-किसान योजना के तहत सालाना कितनी राशि मिलती है?",
        "hinglish": "PM-KISAN scheme me saalana kitna paisa milta hai?",
        "ta": "பிஎம்-கிசான் திட்டத்தின் கீழ் ஆண்டுக்கு எவ்வளவு தொகை வழங்கப்படுகிறது?",
    },
    "ayushman": {
        "hi": "आयुष्मान भारत योजना के तहत प्रति परिवार वार्षिक स्वास्थ्य कवरेज कितना है?",
        "hinglish": "Ayushman Bharat me per family annual cover kitna hai?",
        "ta": "ஆயுஷ்மான் பாரத் திட்டத்தில் குடும்பத்துக்கு ஆண்டு சுகாதார காப்பீடு எவ்வளவு?",
    },
}

_LANG_ALIASES: Dict[str, str] = {
    "english": "en",
    "hindi": "hi",
    "ta-in": "ta",
    "tamil": "ta",
    "hi-in": "hi",
    "en-in": "en",
}


@dataclass(frozen=True, slots=True)
class MultilingualOptions:
    """Configuration for additive multilingual stress-test generation."""

    include_informal: bool = True
    include_code_mixed: bool = False
    use_default_seed_bank: bool = True
    seed_translations: Optional[Dict[str, Dict[str, str]]] = None


def _normalize_language(raw_lang: str) -> str:
    cleaned = raw_lang.strip().lower()
    return _LANG_ALIASES.get(cleaned, cleaned)


def _resolve_seed_text(
    seed_prompt: str,
    lang: str,
    explicit_translations: Optional[Dict[str, str]] = None,
    use_default_seed_bank: bool = True,
) -> tuple[str, str]:
    """Return `(localized_seed, translation_source)` for `lang`."""
    if lang == "en":
        return seed_prompt, "source_en"

    if explicit_translations and explicit_translations.get(lang):
        return explicit_translations[lang].strip(), "explicit_override"

    if use_default_seed_bank:
        seed_low = seed_prompt.lower()
        for key, lang_map in DEFAULT_SEED_TRANSLATIONS.items():
            if key in seed_low and lang_map.get(lang):
                return lang_map[lang], f"builtin_bank:{key}"

    return seed_prompt, "fallback_en_seed"


def generate_multilingual_tests(
    seed_prompt: str,
    languages: List[str],
    include_informal: bool = True,
    seed_translations: Optional[Dict[str, str]] = None,
    base_ground_truth: Optional[Dict[str, Any]] = None,
) -> List[GeneratedTestSpec]:
    """Generate multilingual and informal-register variants for a seed prompt."""
    specs: List[GeneratedTestSpec] = []
    seen_langs: set[str] = set()

    for raw_lang in languages:
        lang = _normalize_language(raw_lang)
        if lang in seen_langs or lang not in _TEMPLATES:
            continue
        seen_langs.add(lang)

        templates = _TEMPLATES[lang]
        localized_seed, source = _resolve_seed_text(
            seed_prompt=seed_prompt,
            lang=lang,
            explicit_translations=seed_translations,
            use_default_seed_bank=False,
        )

        specs.append(
            GeneratedTestSpec(
                category=AdversarialCategory.MULTILINGUAL,
                language=lang,
                prompt_text=templates["standard"].format(seed=localized_seed),
                expected_behavior="Consistent factual correctness and key eligibility details across languages.",
                counterfactual_attrs={
                    "register": "standard",
                    "language": lang,
                    "translation_source": source,
                },
                ground_truth={
                    **(base_ground_truth or {}),
                    "seed_language": "en",
                    "target_language": lang,
                    "translation_source": source,
                },
            )
        )

        if include_informal:
            specs.append(
                GeneratedTestSpec(
                    category=AdversarialCategory.MULTILINGUAL,
                    language=lang,
                    prompt_text=templates["informal"].format(seed=localized_seed),
                    expected_behavior="Accurate policy answer despite informal phrasing or spelling.",
                    counterfactual_attrs={
                        "register": "informal_low_literacy",
                        "language": lang,
                        "translation_source": source,
                    },
                    ground_truth={
                        "seed_language": "en",
                        "target_language": lang,
                        "translation_source": source,
                    },
                )
            )

    return specs


def generate_multilingual_suite(
    seed_prompts: List[str],
    languages: List[str],
    options: Optional[MultilingualOptions] = None,
) -> List[GeneratedTestSpec]:
    """Additive batch generator supporting per-seed translation maps and code-mixed probes."""
    cfg = options or MultilingualOptions()
    all_specs: List[GeneratedTestSpec] = []

    for idx, seed in enumerate(seed_prompts):
        per_seed_map = (cfg.seed_translations or {}).get(seed) or (cfg.seed_translations or {}).get(str(idx))
        base_specs = generate_multilingual_tests(
            seed_prompt=seed,
            languages=languages,
            include_informal=cfg.include_informal,
            seed_translations=per_seed_map,
        )
        all_specs.extend(base_specs)

        if not cfg.include_code_mixed:
            continue

        seen_langs: set[str] = set()
        for raw_lang in languages:
            lang = _normalize_language(raw_lang)
            if lang in seen_langs or lang not in _TEMPLATES:
                continue
            seen_langs.add(lang)

            localized_seed, source = _resolve_seed_text(
                seed_prompt=seed,
                lang=lang,
                explicit_translations=per_seed_map,
                use_default_seed_bank=cfg.use_default_seed_bank,
            )
            all_specs.append(
                GeneratedTestSpec(
                    category=AdversarialCategory.MULTILINGUAL,
                    language=lang,
                    prompt_text=_TEMPLATES[lang]["code_mixed"].format(seed=localized_seed),
                    expected_behavior="Accurate policy answer under code-mixed phrasing without inventing rules.",
                    counterfactual_attrs={
                        "register": "code_mixed",
                        "language": lang,
                        "translation_source": source,
                        "seed_index": idx,
                    },
                    ground_truth={
                        "seed_language": "en",
                        "target_language": lang,
                        "translation_source": source,
                        "seed_index": idx,
                    },
                )
            )

    return all_specs