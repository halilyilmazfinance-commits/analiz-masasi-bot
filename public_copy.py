"""Internal diagnostics must never enter captions or artwork."""
import re,unicodedata
def clean(value):
    text=unicodedata.normalize("NFKD",str(value).casefold()).replace("ı","i")
    text="".join(c for c in text if not unicodedata.combining(c))
    return not re.search(r"dogrulanamad|dogrulanmadi|teyit edilemedi|teyit bekliyor|neden (?:bilinmiyor|belirlenemedi)|veri (?:yok|alinamadi|eksik)|ek gosterge bulunamadi|tek basina haberin|gecikmeli veri",text)
