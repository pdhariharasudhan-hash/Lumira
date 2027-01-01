import re
import unicodedata


class LanguageDetectionService:
    """Detect script plus a bounded lexicon of common romanized Tamil words."""

    TAMIL_ROMANIZED_TERMS = {
        "aama", "aamaam", "anga", "angey", "appo", "enna", "ennaku",
        "enakku", "enga", "engae", "epdi", "eppadi", "inga", "inge",
        "illa", "illai", "inniku", "iniku", "ippo", "iruka", "irukku",
        "irukken", "iruken", "irukiren", "irukkiren", "irukkum", "kaami", "kaaminga", "kaatu", "kaattunga", "konjam",
        "nalla", "naalai", "naan", "naanga", "nee", "neenga", "oru", "paathu", "pannu",
        "pannalam", "pannalaam", "pannunga", "pannitu", "panra", "panren", "parunga", "po",
        "mudiyuma", "mudiyum", "venam", "romba", "sari", "seri", "sei", "seiya", "seiyunga", "sollu",
        "sollunga", "thodar", "thodaru", "thodarunga", "thedu",
        "thedunga", "vaa", "vaanga", "venum", "vendum", "yen",
        "yenna", "unga", "ungalukku", "vanakkam", "nandri", "dayavuseithu",
        "dayavuseidhu", "kudunga", "kodunga", "eduthu", "ezhuthu",
        "ezhuthunga", "padi", "padikka", "padikkalam", "paarunga",
        "kaamichu", "theriyala", "theriyum", "mudikka", "mudichiten",
        "thirumba", "marubadiyum", "thayavu", "seithu", "seyyunga",
    }

    def detect_many(self, texts):
        if not isinstance(texts, list):
            raise ValueError("texts must be a list")
        if len(texts) > 100:
            raise ValueError("at most 100 texts may be detected at once")
        return [self.detect(text) for text in texts]

    def detect(self, text: str):
        if not isinstance(text, str) or not text.strip():
            return {"language": "unknown", "confidence": 0.0}

        # Tamil numerals, symbols and isolated combining marks alone do not
        # establish that a message contains Tamil language text.
        tamil_found = any("\u0B80" <= char <= "\u0BFF" and unicodedata.category(char).startswith("L")
                          for char in text)
        ascii_tokens = re.findall(r"[a-z]+", text.lower())
        english_script_found = bool(ascii_tokens)

        # Tamil Unicode mixed with ASCII words is unambiguously mixed-script input.
        if tamil_found and english_script_found:
            return {"language": "ta-en", "confidence": 1.0}
        if tamil_found:
            return {"language": "ta", "confidence": 1.0}

        # Transliteration cannot be inferred perfectly. Use a bounded phrase lexicon,
        # and only label it mixed when at least one non-Tamil token is also present.
        tamil_tokens = [token for token in ascii_tokens if token in self.TAMIL_ROMANIZED_TERMS]
        if tamil_tokens:
            english_tokens = [token for token in ascii_tokens if token not in self.TAMIL_ROMANIZED_TERMS]
            if english_tokens:
                return {"language": "ta-en", "confidence": 0.85}
            return {"language": "ta", "confidence": 0.8}

        if english_script_found:
            return {"language": "en", "confidence": 1.0}
        return {"language": "unknown", "confidence": 0.0}
