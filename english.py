"""Everything in English: translates foreign headlines and opens their articles through a translated page."""
import re
import threading
import time
from urllib.parse import quote

import requests

LANGUAGES = {"fr": "French", "it": "Italian", "de": "German", "es": "Spanish", "pt": "Portuguese", "nl": "Dutch", "ja": "Japanese", "zh-CN": "Chinese", "ko": "Korean", "ru": "Russian"}
AGENT = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
FOREIGN = set("le la les des du est une dans pour sur avec aux et il di della che per del con nel gli dei alla der die das und für mit von ist im den el los las para por como más em não uma het een van voor".split())
ENGLISH = set("the of to and in for on with is at as by a an from after are its be will how why what".split())
_pause, _turn, _last = {}, threading.Lock(), [0.0]


def looks_foreign(title):
    if re.search(r"[\u0400-\u04ff\u0600-\u06ff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", title):
        return True
    words = re.findall(r"[^\W\d_]+", title.lower())
    foreign = sum(w in FOREIGN for w in words)
    return foreign >= 2 and foreign > sum(w in ENGLISH for w in words)


def google(titles, lang):
    """One request for many headlines, one per line. Requests wait in a queue, one a second."""
    for attempt in range(2):
        with _turn:
            time.sleep(max(0, _last[0] + 1.1 - time.time()) + 4 * attempt)
            _last[0] = time.time()
            r = requests.post("https://translate.googleapis.com/translate_a/single", params={"client": "gtx", "sl": lang, "tl": "en", "dt": "t"},
                              data={"q": "\n".join(titles)}, headers=AGENT, timeout=12)
        if r.ok:
            break
    r.raise_for_status()
    d = r.json()
    lines = [x.strip() for x in "".join(part[0] or "" for part in d[0]).split("\n")]
    if len(lines) != len(titles) or not all(lines):
        raise ValueError("the lines do not match")
    return lines, d[2] if len(d) > 2 and isinstance(d[2], str) else lang


def mymemory(titles, lang):
    """Second service, used when the first does not answer. It allows only a few headlines a day."""
    if lang == "auto":
        raise ValueError("needs a language")
    out = []
    for t in titles[:12]:
        r = requests.get("https://api.mymemory.translated.net/get", params={"q": t[:450], "langpair": f"{lang}|en"}, headers=AGENT, timeout=8)
        r.raise_for_status()
        d = r.json()
        if d.get("quotaFinished") or str(d.get("responseStatus")) != "200":
            raise ValueError("daily limit reached")
        out.append(d["responseData"]["translatedText"])
    return out, lang


def translate(titles, lang):
    """{original: (English, language)} for as many titles as possible."""
    done, batch, size = {}, [], 0
    batches = []
    for t in dict.fromkeys(titles):
        if batch and (len(batch) >= 25 or size + len(t) > 3000):
            batches.append(batch)
            batch, size = [], 0
        batch.append(t)
        size += len(t)
    if batch:
        batches.append(batch)
    for batch in batches:
        for service in (google, mymemory):
            if time.time() < _pause.get(service, 0):
                continue
            try:
                english, found = service(batch, lang)
                done |= {o: (e, found) for o, e in zip(batch, english)}
                break
            except ValueError as e:
                if service is mymemory:
                    _pause[service] = time.time() + 3600
                print(f"[english] {service.__name__}: {e}", flush=True)
            except Exception as e:
                _pause[service] = time.time() + (60 if service is google else 900)
                print(f"[english] {service.__name__}: {type(e).__name__}", flush=True)
    return done


def page(url, lang):
    """The article itself, translated by Google. Links of Google News cannot go through it."""
    if not url.startswith("http") or "news.google.com" in url:
        return url
    return f"https://translate.google.com/translate?sl={lang}&tl=en&hl=en&u={quote(url, safe='')}"
