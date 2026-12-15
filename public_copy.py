"""Internal diagnostics must never enter captions or artwork."""
import re,unicodedata
def clean(value):
    text=unicodedata.normalize("NFKD",str(value).casefold()).replace("ı","i")
    text="".join(c for c in text if not unicodedata.combining(c))
    if re.search(r"\b(?:ekonomi\W+okulu|bir verinin onceki aya gore artmasi|taslak reddedildi|sistem hatasi|kaynak hatasi|icerik uretilemedi|model hatasi|gorsel yuklenemedi|bagimsiz teyit eksik)\b",text): return False
    return not re.search(r"(?:buffer|gemini|api) (?:hatasi|kotasi|yaniti)|taslak (?:uret|bulun)|kaynak (?:okunamadi|bulunamadi)|veri (?:bulunamadi|bekleniyor)|gosterge (?:alinamadi|bulunamadi)|teyit edileme|dogrulanamad|dogrulanmadi|teyit edilemedi|teyit bekliyor|neden (?:bilinmiyor|belirlenemedi)|veri (?:yok|alinamadi|eksik)|ek gosterge bulunamadi|tek basina haberin|gecikmeli veri",text)
