"""Hindi. Fixed translations of the fixed wording, and the extra checks on a Hindi explanation.

The verdict, the evidence rows and every number stay exactly as the rules produced them.
Only three things change language: the headline and the advice (translated here, by hand)
and the explanation (written by the model, then checked below and in ai._judge).
The checks are cruder than the English ones, so they drop more. A dropped explanation
costs nothing: the page still shows the verdict and the evidence.
"""
import re

ADVICE = {
    "clone": [
        "पैसे मत भेजिए और अपना शोध-पत्र भी मत भेजिए।",
        "अगर पैसे भेज चुके हैं, तो आज ही अपने बैंक को बताइए और यह ईमेल सँभालकर रखिए।",
        "शोध-पत्र सिर्फ़ ऊपर दिखाई गई असली साइट से ही जमा कीजिए।",
    ],
    "likely_clone": [
        "जब तक जाँच न कर लें, भुगतान रोककर रखिए।",
        "ऊपर दिखाई गई दर्ज साइट खुद खोलिए और वहाँ अपना शोध-पत्र या यही 'कॉल फ़ॉर पेपर्स' ढूँढ़िए।",
        "संपादक को दर्ज साइट पर दिए पते से लिखिए, इस ईमेल में दिए पते से नहीं।",
    ],
    "match": [
        "यह लिंक इस जर्नल के दर्ज पते पर ही जाता है।",
        "इससे सिर्फ़ यह पता चलता है कि साइट असली है। जर्नल अच्छा है या नहीं, यह इससे पता नहीं चलता, इसलिए अपने गाइड से ज़रूर पूछिए।",
    ],
    "unconfirmed": [
        "फ़ैसला करने लायक जानकारी Kasauti को रिकॉर्ड में नहीं मिली।",
        "portal.issn.org पर ISSN खोजिए और वहाँ दिए पते को अपने लिंक से मिलाइए।",
        "कुछ भी भुगतान करने से पहले अपने गाइड या लाइब्रेरियन से पूछिए।",
    ],
    "need_issn": [
        "सिर्फ़ लिंक से जर्नल का पता नहीं चल पाया। साथ में उसका ISSN (1234-5678 जैसा 8 अंकों का नंबर) डालिए, या पूरा ईमेल पेस्ट कीजिए।",
        "कुछ भी भुगतान करने से पहले अपने गाइड या लाइब्रेरियन से पूछिए।",
    ],
}


def headline(result):
    site, verdict = result.get("site"), result["verdict"]
    if verdict == "clone":
        return f"{site} एक असली जर्नल का क्लोन है।"
    if verdict == "likely_clone":
        return f"{site} शायद असली जर्नल की साइट नहीं है।"
    if verdict == "match":
        if "Retraction Watch" in result["headline"]:
            return f"Retraction Watch के अनुसार {site} ही असली साइट है।"
        return f"{site} इस जर्नल की दर्ज साइट है।"
    if not site:
        return "जाँचने के लिए कोई जर्नल साइट नहीं मिली। आपको भेजे गए लिंक को दर्ज साइट से मिलाइए।"
    return f"{site} के बारे में पक्का नहीं कहा जा सकता।"


DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_NUKTA = "\u093c"  # फ़र्ज़ी and फर्जी are the same word
_LETTER = re.compile(r"[\u0904-\u0939\u0958-\u0961]")
# Conclusions no rule here can support: fraud, crime, money.
_OVERREACH = ("धोख", "ठग", "फर्ज", "जालसाज", "अपराध", "अवैध", "गैरकानूनी", "चोरी", "घोटाल",
              "भुगतान", "शुल्क", "फीस", "पैस", "रुपय", "रुपए")
_HEDGE = ("शायद", "संभव", "सम्भव")
_SURE = re.compile(r"(?:निश्चित|पक्क|यकीनन|बेशक)(?![^।]{0,15}नहीं)")  # "पक्का नहीं" is a hedge, not a claim
_LABELS = ("नकली", "स्कैम", "सुरक्षित")


def _hedged(s):
    return any(h in s for h in _HEDGE)


def problem(said, verdict):
    """Why a Hindi explanation must be dropped, or '' if it may stand."""
    s = said.replace(_NUKTA, "")
    if len(_LETTER.findall(s)) < 30:
        return "not in Hindi"
    for w in _OVERREACH:
        if w in s:
            return "goes beyond the evidence: " + w
    sentences = [x for x in re.split(r"।|[.?!](?:\s|$)", s) if x.strip()]
    if verdict == "clone":
        if _hedged(s) or re.search(r"(?:क्लोन|नकल) नहीं", s):
            return "contradicts the verdict: softened a known clone"
    elif verdict == "likely_clone":
        if not _hedged(s):
            return "dropped the word probably"
        if _SURE.search(s):
            return "contradicts the verdict: states it as certain"
        if any("असली" in x and "नहीं" in x and not _hedged(x) for x in sentences):
            return "contradicts the verdict: says flatly it is not the real one"
    elif verdict == "match":
        if any(w in s for w in _LABELS + ("भरोसेमंद", "विश्वसनीय", "प्रतिष्ठित", "उच्च गुणवत्ता", "अच्छी गुणवत्ता")):
            return "contradicts the verdict: judges the journal"
        if re.search(r"क्लोन (?:साइट )?नहीं (?:है|हैं|मान|हो)", s):  # being off the list does not prove that
            return "goes beyond the evidence: says it is not a clone"
    else:  # unconfirmed
        if any(w in s for w in _LABELS) or _SURE.search(s):
            return "contradicts the verdict: takes a side"
        if any(re.search(r"(?:क्लोन|असली|वास्तविक)[^।]*है", x) and not re.search(r"नहीं|या |कि ", x) and not _hedged(x) for x in sentences):
            return "contradicts the verdict: takes a side"
    return ""
