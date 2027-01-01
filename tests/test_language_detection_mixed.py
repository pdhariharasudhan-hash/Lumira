from app.services.language.language_detection_service import LanguageDetectionService


def test_detects_tamil_english_mixed_script():
    result = LanguageDetectionService().detect("எனக்கு build a robot வேண்டும்")
    assert result["language"] == "ta-en"


def test_detects_romanized_tamil_mixed_with_english():
    result = LanguageDetectionService().detect("naan build a robot")
    assert result["language"] == "ta-en"


def test_detects_pure_tamil_unicode_and_romanized_tamil():
    detector = LanguageDetectionService()
    assert detector.detect("வணக்கம், நீங்கள் எப்படி இருக்கிறீர்கள்")["language"] == "ta"
    assert detector.detect("naan nalla irukken")["language"] == "ta"


def test_english_is_not_misclassified_as_tamil():
    assert LanguageDetectionService().detect("Please build a robot")["language"] == "en"


def test_tamil_numerals_do_not_make_english_input_mixed():
    detector = LanguageDetectionService()
    assert detector.detect('Page ௧௨')['language'] == 'en'
    assert detector.detect('௧௨')['language'] == 'unknown'
    assert detector.detect('பக்கம் ௧௨')['language'] == 'ta'


def test_common_romanized_tamil_variants():
    detector = LanguageDetectionService()
    assert detector.detect('vanakkam nandri')['language'] == 'ta'
    assert detector.detect('notes kudunga')['language'] == 'ta-en'
    assert detector.detect('lesson thirumba padikka')['language'] == 'ta-en'
    assert detector.detect('Please read the lesson')['language'] == 'en'
