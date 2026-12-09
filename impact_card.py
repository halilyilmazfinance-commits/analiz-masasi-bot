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


def typeset(draw, text, box, start, minimum, style, color, center=False):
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
    paper, ink, muted, gold = "#F4EFE4", "#11232A", "#526066", "#D8AF6C"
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
    stamp = datetime.fromtimestamp(item["stamp"],ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y   •   %H:%M TSİ")
    d.text((1544,25),stamp,font=font(22,"regular"),fill=paper,anchor="rt")
    label = THEMES.get(x.get("category"),THEMES["macro"])[0]
    d.line((58,119,101,119),fill=gold,width=4)
    d.text((118,106),label,font=font(24,"bold"),fill=gold,anchor="lt")
    from event_desk import card_facts
    facts=card_facts(item,x)
    if facts:
        typeset(d,x["headline"],(57,146,928,317),54,28,"display","#FFFAF0",True)
        width=865//len(facts)
        for index,(name,value) in enumerate(facts):
            left=58+index*width
            d.line((left,329,left+width-20,329),fill=gold,width=2)
            typeset(d,name,(left,339,left+width-16,370),20,15,"bold",gold)
            typeset(d,value,(left,371,left+width-16,412),30,16,"bold",paper)
    else:
        typeset(d,x["headline"],(57,158,928,401),64,34,"display","#FFFAF0",True)
    d.text((59,420),"★"*x["stars"]+"☆"*(3-x["stars"]),font=font(26,"bold"),fill=gold,anchor="lt")
    typeset(d,"Kaynak  /  "+item["source"],(195,419,925,459),22,16,"regular","#E2E4E0")
    products=x["products"]
    d.rectangle((0,544,1599,1102),fill="#F3F1E9")
    d.rectangle((52,535,196,546),fill="#D8AF6C")
    d.text((57,573),"Piyasa etkisi",font=font(49,"display"),fill=ink,anchor="lt")
    d.text((1538,593),"KOŞULLU GÖRÜNÜM",font=font(20,"bold"),fill=muted,anchor="rt")
    top=657
    step=421//len(products)
    for index,product in enumerate(products):
        y=top+step*index
        d.line((57,y,1540,y),fill="#B2B9B3",width=2)
        direction=product["direction"]
        color={"yükseliş":"#12654D","düşüş":"#983F38","belirsiz":"#805920"}[direction]
        arrow={"yükseliş":"↑","düşüş":"↓","belirsiz":"↔"}[direction]
        label={"yükseliş":"Yukarı eğilim","düşüş":"Aşağı eğilim","belirsiz":"Yön belirsiz"}[direction]
        mid=y+step//2
        d.ellipse((59,mid-36,131,mid+36),fill=color)
        d.text((95,mid-1),arrow,font=font(41,"bold"),fill="white",anchor="mm")
        asset=DISPLAY.get(product["asset"],product["asset"])
        typeset(d,asset,(154,mid-58,655,mid+15),48,25,"bold",ink,True)
        d.text((155,mid+21),label,font=font(24,"bold"),fill=color,anchor="lt")
        d.line((678,y+17,678,y+step-16),fill="#BDC4BF",width=2)
        typeset(d,product["reason"],(718,y+12,1535,y+step-10),44 if len(products)==1 else 32,20,"regular",ink,True)
    d.rectangle((0,1102,1599,1199),fill=ink)
    d.rectangle((58,1133,65,1170),fill=gold)
    typeset(d,x["question"],(92,1112,1533,1190),31,22,"bold",paper,True)
    im.save(path)
    return path
