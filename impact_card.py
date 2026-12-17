"""Render self-contained editorial news artwork from verified publication fields."""
from datetime import datetime
from functools import lru_cache
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, ImageOps
from graphics import THEMES
from post_format import DISPLAY, FormatError


@lru_cache(maxsize=160)
def font(size, style):
    names = {"display": "DejaVuSerif-Bold", "bold": "DejaVuSans-Bold", "regular": "DejaVuSans"}
    return ImageFont.truetype(names[style] + ".ttf", size)


def typeset(draw, text, box, start, minimum, style, color, center=False, measure_only=False):
    left, top, right, bottom = box
    for size in range(start, minimum - 1, -1):
        face = font(size, style)
        lines = []
        for word in text.split():
            if lines and draw.textlength(lines[-1] + " " + word, font=face) <= right - left:
                lines[-1] += " " + word
            else:
                lines.append(word)
        step = round(size * 1.22)
        height = step * len(lines)
        if height > bottom-top or any(draw.textlength(line,font=face)>right-left for line in lines):
            continue
        if measure_only:
            return
        y = top + (bottom-top-height)//2 if center else top
        for line in lines:
            draw.text((left,y),line,font=face,fill=color,anchor="lt")
            y += step
        return
    raise FormatError("Görsel metni ayrılan alana sığmıyor")


def subject(x):
    title = x["headline"].casefold()
    for pattern, index in ((r"bitcoin|ethereum|kripto",2),(r"petrol|brent|doğal gaz|opec",1),
                           (r"altın|gümüş|maden|ham madde|bakır",0),
                           (r"asgari ücret|istanbul|türkiye|türkiye’de",4),
                           (r"\bfed\b|\becb\b|merkez bankası|faiz kararı",3)):
        if re.search(pattern,title):
            return index
    return {"metals":0,"energy":1,"crypto":2,"centralbank":3,"turkey":4}.get(x.get("category"),5)


def render_card(item,x,path="news.png"):
    from public_copy import clean
    if not clean([x.get(k) for k in ("headline","text","products","question","facts")]):
        raise FormatError("Yayın dili")
    paper, ink, muted, gold = "#F4EFE4", "#11232A", "#526066", "#D8AF6C"
    category=x.get("category","macro")
    ink,gold={"energy":("#132F35","#FFBE75"),"crypto":("#241C42","#FFCE72"),
              "turkey":("#381828","#FFBAAB"),"centralbank":("#142943","#EBCB82"),
              "macro":("#102C3D","#88E2CF")}.get(category,(ink,gold))
    im = Image.new("RGB",(1600,1200),"#0D1C23")
    if "sendikasyon" in x["headline"].lower():
        with Image.open(Path(__file__).with_name("istanbul-finans.png")) as img:
            photo=img.convert("RGB")
    else:
        with Image.open(Path(__file__).with_name("editorial-photos.png")) as sheet:
            w,h=sheet.size
            row,col=divmod(subject(x),3)
            photo=sheet.crop((col*w//3+3,row*h//2+3,(col+1)*w//3-3,(row+1)*h//2-3))
    hero=ImageOps.fit(photo,(1600,564),method=Image.Resampling.LANCZOS)
    mask=Image.new("L",(1600,1))
    mask.putdata([round(245-215*min(1,max(0,(i-490)/800))) for i in range(1600)])
    hero.paste(Image.new("RGB",hero.size,"#0C1E2B"),(0,0),mask.resize(hero.size))
    im.paste(hero)
    d = ImageDraw.Draw(im)
    d.rectangle((0,0,1599,75),fill=ink)
    # Bespoke masthead with ascending market bars.
    for i,bar in enumerate((12,22,34)):
        d.rectangle((57+i*11,52-bar,63+i*11,52),fill=gold)
    d.text((108,21),"ANALİZ MASASI",font=font(29,"bold"),fill=paper,anchor="lt")
    if x.get("stars")==3 and x.get("score",0)>=90:
        d.rounded_rectangle((635,11,965,64),12,fill="#AD283B")
        d.text((800,37),"KRİTİK GELİŞME",font=font(25,"bold"),fill="white",anchor="mm")
    stamp = datetime.fromtimestamp(item["stamp"],ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y   •   %H:%M TSİ")
    d.text((1544,25),"Kaynak saati  /  "+stamp,font=font(22,"regular"),fill=paper,anchor="rt")
    label = THEMES.get(x.get("category"),THEMES["macro"])[0]
    d.line((58,119,101,119),fill=gold,width=4)
    d.text((118,106),label,font=font(24,"bold"),fill=gold,anchor="lt")
    from event_desk import card_facts
    facts=card_facts(item,x)
    session=x.get("series")=="Piyasa açılış ve kapanışları" or x.get("observed_move")
    if facts and category in ("energy","turkey","centralbank","crypto","equities") and len(facts)<=3:
        typeset(d,("BIST 100  /  "+facts[0][0] if session and x["products"][0]["asset"]=="BIST 100" else x["headline"]),(57,154,909,401),61,28,"display","#FFFAF0",True)
        # Stack verified figures on a photo-backed rail in policy and commodity editions.
        top=421-103*len(facts)
        for index,(name,value) in enumerate(facts):
            y=top+index*103
            d.rounded_rectangle((1050,y,1543,y+95),radius=16,fill=ink)
            d.rectangle((1050,y+15,1056,y+80),fill=gold)
            typeset(d,name,(1075,y+6,1525,y+39),23,15,"bold",gold)
            typeset(d,value,(1075,y+40,1525,y+90),36,16,"bold",paper)
    elif facts:
        typeset(d,x["headline"],(57,146,928,317),54,28,"display","#FFFAF0",True)
        width=865//len(facts)
        for index,(name,value) in enumerate(facts):
            left=58+index*width
            d.rounded_rectangle((left-5,327,left+width-12,415),radius=12,fill=ink,outline=gold,width=2)
            typeset(d,name,(left,339,left+width-16,370),20,15,"bold",gold)
            typeset(d,value,(left,371,left+width-16,412),30,16,"bold",paper)
    else:
        typeset(d,x["headline"],(57,158,928,401),64,34,"display","#FFFAF0",True)
    d.text((59,420),"★"*x["stars"]+"☆"*(3-x["stars"]),font=font(26,"bold"),fill=gold,anchor="lt")
    typeset(d,"Kaynak  /  "+item["source"],(195,419,925,459),22,16,"regular","#E2E4E0")
    products=x["products"]
    d.rectangle((0,544,1599,1102),fill="#F3F1E9")
    d.rectangle((52,535,196,546),fill="#D8AF6C")
    d.text((57,573),{"energy":"Enerji ve arz dengesi","crypto":"Kripto varlıklara etkisi","centralbank":"Kararın piyasa etkisi","equities":"Endeks ve piyasa genişliği" if session else "Hisse piyasasına etkisi","impact":"Veri sonrası tepki","turkey":"Türkiye piyasa etkisi"}.get(x.get("category"),"Piyasa etkisi"),font=font(49,"display"),fill=ink,anchor="lt")
    d.text((1538,593),"KOŞULLU GÖRÜNÜM",font=font(20,"bold"),fill=muted,anchor="rt")
    # Use the verified story summary to put the analyst's interpretation in context.
    summary = " ".join(str(x.get("text") or "").split())
    first_sentence = re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ])", summary, maxsplit=1)[0]
    top = 657
    if first_sentence and first_sentence.rstrip(".").casefold() != x["headline"].rstrip(".").casefold():
        try:
            typeset(d,first_sentence,(259,471,1539,535),26,20,"regular",paper,True,measure_only=True)
        except FormatError:
            pass
        else:
            # The solid band keeps factual copy legible across every photograph.
            d.rectangle((0,461,1599,543),fill=ink)
            d.rectangle((57,480,63,521),fill=gold)
            d.text((83,490),"HABER ÖZETİ",font=font(22,"bold"),fill=gold,anchor="lt")
            typeset(d,first_sentence,(259,471,1539,535),26,20,"regular",paper,True)
    if category in ("energy","crypto","turkey","centralbank"):
        d.rectangle((0,544,17,1101),fill=ink)
        d.rectangle((18,544,25,1101),fill=gold)
    if str(x.get("story_key","")).startswith("cpi") and x.get("comparisons") and x.get("facts") and x["facts"][0][0]=="Gerçekleşen":
        d.rectangle((975,575,1599,640),fill=paper)
        d.rounded_rectangle((1000,576,1540,632),14,fill=ink)
        d.text((1270,604),"AYLIK TÜFE  •  BEKLENTİ ANALİZİ",font=font(23,"bold"),fill=gold,anchor="mm")
    step=(1078-top)//len(products)
    for index,product in enumerate(products):
        y=top+step*index
        d.line((57,y,1540,y),fill="#B2B9B3",width=2)
        direction=product["direction"]
        color={"yükseliş":"#12654D","düşüş":"#983F38","belirsiz":"#805920"}[direction]
        arrow={"yükseliş":"↑","düşüş":"↓","belirsiz":"↔"}[direction]
        label={"yükseliş":"Yukarı eğilim","düşüş":"Aşağı eğilim","belirsiz":"Yön belirsiz"}[direction]
        if session: label="Gerçekleşen hareket"
        mid=y+step//2
        panel = {"yükseliş":"#E0EEE6","düşüş":"#F4E5E0","belirsiz":"#EFE6D4"}[direction]
        d.rounded_rectangle((57,y+8,657,y+step-8),radius=18,fill=panel)
        d.ellipse((74,mid-36,146,mid+36),fill=color)
        d.text((110,mid-1),arrow,font=font(41,"bold"),fill="white",anchor="mm")
        asset=DISPLAY.get(product["asset"],product["asset"])
        typeset(d,asset,(166,mid-58,636,mid+15),48,25,"bold",ink,True)
        d.text((167,mid+21),label,font=font(24,"bold"),fill=color,anchor="lt")
        d.line((678,y+17,678,y+step-16),fill="#BDC4BF",width=2)
        explanation_top = y + 12
        if len(products)==1:
            explanation_top = y + 98
            d.text((718,y+54),"FİYATLAMAYI NE BELİRLER?",font=font(24,"bold"),fill=color,anchor="lt")
        from market_events import indicator
        note=indicator(x,product)
        if len(products)==1 and product["asset"]=="BIST 100" and session:
            typeset(d,product["reason"],(718,explanation_top,1535,y+226),36,21,"regular",ink,True)
            d.line((718,y+238,1535,y+238),fill="#BDC4BF",width=2)
            d.text((718,y+260),"İZLENECEK GÖSTERGELER",font=font(22,"bold"),fill=muted,anchor="lt")
            typeset(d,"Yükselen ve düşen hisse sayıları ile sektörlerin işlem hacmi, hareketin ne kadar yaygın olduğunu gösterir.",(718,y+300,1535,y+step-8),29,20,"regular",ink,True)
        elif len(products)==1 and note and step>=365:
            typeset(d,product["reason"],(718,explanation_top,1535,y+222),35,21,"regular",ink,True)
            d.line((718,y+236,1535,y+236),fill="#BDC4BF",width=2)
            d.text((718,y+250),"İZLENECEK GÖSTERGELER",font=font(22,"bold"),fill=muted,anchor="lt")
            typeset(d,note,(718,y+287,1535,y+step-8),29,19,"regular",ink,True)
        else:
            typeset(d,product["reason"],(718,explanation_top,1535,y+step-10),44 if len(products)==1 else 32,20,"regular",ink,True)
    d.rectangle((0,1102,1599,1199),fill=ink)
    d.rectangle((58,1133,65,1170),fill=gold)
    typeset(d,x["question"],(92,1112,1533,1190),31,22,"bold",paper,True)
    im.save(path)
    return path
