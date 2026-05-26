"""
tokenizer.py
Tokeniseur bilingue FR + AR avec :
  - Nettoyage & normalisation unicode
  - Suppression des stop words (FR + AR)
  - Stemming léger (suffixes FR / préfixes-suffixes AR)
  - Détection automatique de langue
  - N-grammes (unigrammes + bigrammes)
"""

import re
import unicodedata
import math

# ── Stop words français ────────────────────────────────────────────────────
STOP_FR = {
    "le","la","les","un","une","des","du","de","d","l","au","aux",
    "et","ou","mais","donc","or","ni","car","si","que","qui","quoi",
    "dont","où","ce","cet","cette","ces","mon","ma","mes","ton","ta",
    "tes","son","sa","ses","notre","votre","leur","leurs",
    "je","tu","il","elle","nous","vous","ils","elles","me","te","se",
    "lui","y","en","est","sont","être","avoir","a","ai","as","ont","été",
    "moi","toi","soi","eux","on","là","ici","par","pour","sur","sous",
    "dans","avec","sans","entre","vers","chez","très","plus","moins",
    "bien","mal","peu","beaucoup","comment","quand","pourquoi","combien",
    "quel","quelle","quels","quelles","vos","svp","puis","peut","dire",
    "savoir","merci","bonjour","voudrais","veux","indiquer","m","t","s",
    "j","n","c"
}

# ── Stop words arabe ───────────────────────────────────────────────────────
STOP_AR = {
    "في","من","على","إلى","عن","مع","هذا","هذه","ذلك","تلك","التي","الذي",
    "أن","إن","كان","كانت","هو","هي","هم","هن","أنا","أنت","أنتم",
    "نحن","لي","له","لها","لهم","قد","لقد","كل","بعض","أي","أيضا",
    "فقط","حتى","لكن","وأن","وفي","وعلى","ما","لا","يا","ال","و",
    "ب","ك","ف","أو","ثم","بل","إذا","لو","لم","لن","هل",
    "ماذا","متى","أين","كيف","كم","ممكن","أخبرني","اخبرني",
    "عندي","عندك","لديك","لدي","يمكن","اريد","أريد"
}

# ── Stemming français (suffixes courants) ──────────────────────────────────
FR_SUFFIXES = [
    "issement","issements","issement","ements","ement","tions","tion",
    "iers","ière","ier","eurs","euse","eur","ants","ante","ant",
    "ées","ée","ers","er","ais","ait","ons","ez","es","e","s"
]

def stem_fr(word: str) -> str:
    if len(word) <= 4:
        return word
    for suf in FR_SUFFIXES:
        if word.endswith(suf) and len(word) - len(suf) >= 3:
            return word[: len(word) - len(suf)]
    return word

# ── Normalisation + stemming arabe ────────────────────────────────────────
AR_PREFIXES = ["ال","وال","بال","كال","فال","لل","وب","وف","وك","لي","في","من","على","إلى","عن"]
AR_SUFFIXES_LIST = ["ها","هم","هن","كم","كن","ون","ين","ات","ية","تي","ني","نا","اً"]

def normalize_arabic(text: str) -> str:
    text = re.sub(r"[أإآ]", "ا", text)       # uniformiser alef
    text = re.sub(r"ة", "ه", text)            # ta marbuta
    text = re.sub(r"ى", "ي", text)            # alef maqsura
    text = re.sub(r"[\u064B-\u065F]", "", text) # diacritiques
    return text

def stem_ar(word: str) -> str:
    if len(word) <= 3:
        return word
    w = word
    for pre in AR_PREFIXES:
        if w.startswith(pre) and len(w) - len(pre) >= 3:
            w = w[len(pre):]
            break
    for suf in AR_SUFFIXES_LIST:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: len(w) - len(suf)]
            break
    return w

# ── Détection de langue ────────────────────────────────────────────────────
def detect_lang(text: str) -> str:
    arabic = len(re.findall(r"[\u0600-\u06FF]", text))
    total  = len(re.sub(r"\s", "", text)) or 1
    return "ar" if arabic / total > 0.3 else "fr"

# ── Tokeniseur principal ───────────────────────────────────────────────────
def tokenize(text: str, stem: bool = True, remove_stops: bool = True) -> dict:
    lang = detect_lang(text)

    # 1. Minuscules
    clean = text.lower()

    # 2. Normalisation arabe
    if lang == "ar":
        clean = normalize_arabic(clean)

    # 3. Suppression ponctuation (garder lettres, chiffres, espaces)
    clean = re.sub(r"[^\w\s]", " ", clean, flags=re.UNICODE)
    clean = re.sub(r"\s+", " ", clean).strip()

    # 4. Découpage
    tokens = [t for t in clean.split() if len(t) >= 2]

    # 5. Stop words
    if remove_stops:
        stops = STOP_AR if lang == "ar" else STOP_FR
        tokens = [t for t in tokens if t not in stops]

    # 6. Stemming
    if stem:
        tokens = [stem_ar(t) if lang == "ar" else stem_fr(t) for t in tokens]

    # 7. Filtrer résidus trop courts
    tokens = [t for t in tokens if len(t) >= 2]

    return {"tokens": tokens, "lang": lang}

# ── N-grammes (unigrammes + bigrammes) ────────────────────────────────────
def make_ngrams(tokens: list, n: int = 2) -> list:
    result = list(tokens)
    for i in range(len(tokens) - n + 1):
        result.append("_".join(tokens[i: i + n]))
    return result
