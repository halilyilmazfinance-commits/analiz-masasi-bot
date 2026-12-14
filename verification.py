"""Check Buffer's sent copy without retrying uncertain deliveries."""
import re,unicodedata
def normalized(t):
    return " ".join(unicodedata.normalize("NFC",re.sub(r"https?://\S+","<url>",t)).split())
def verify(e,node):
    expected=e.get("submitted_text")
    actual=node.get("text")
    issues=[]
    unknown=[]
    if not actual or not expected:
        unknown.append("metin")
    else:
        if normalized(actual)!=normalized(expected): issues.append("metin")
        if e.get("kind")=="haber":
            from post_format import DIRECTIONS,DISPLAY
            for p in e.get("products",[]):
                name=DISPLAY.get(p["asset"],p["asset"])
                if name+" "+DIRECTIONS.get(p["direction"],"?") not in normalized(actual):
                    issues.append("ürün veya yön")
    if e.get("image"):
        if node.get("assets") is None:
            unknown.append("görsel")
        elif not any(a and a.get("__typename")=="ImageAsset" for a in node["assets"]):
            issues.append("görsel")
    e["delivery_check"]=("Uyuşmazlık • "+", ".join(issues) if issues else
        "Doğrulanamadı • "+", ".join(unknown) if unknown else "Buffer • eşleşti")
