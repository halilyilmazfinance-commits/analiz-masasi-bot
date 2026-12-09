"""Render self-contained editorial news artwork from verified publication fields."""
from datetime import datetime
from functools import lru_cache
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, ImageOps
from graphics import THEMES
from post_format import DIRECTIONS, FormatError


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
    with Image.open(Path(__file__).with_name("editorial-photos.png")) as sheet:
        w,h = sheet.size
        row, col = divmod(subject(x), 3)
        photo = sheet.crop((col*w//3+3,row*h//2+3,(col+1)*w//3-3,(row+1)*h//2-3))
    # Full-height photographic panel blends into the dark headline field.
    hero = Image.new("RGB",(1600,469),"#0D1C23")
    photo = ImageOps.fit(photo,(880,469),method=Image.Resampling.LANCZOS)
    mask = Image.new("L",(880,1))
    mask.putdata([round(255*min(1,i/320)) for i in range(880)])
    hero.paste(photo,(720,0),mask.resize(photo.size))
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
    d.rectangle((0,467,1599,471),fill=gold)
    d.rounded_rectangle((48,488,1552,644),radius=18,fill="#172C36",outline="#36515B",width=2)
    d.text((76,505),"HABERİN ÖZÜ",font=font(22,"bold"),fill=gold,anchor="lt")
    typeset(d,x.get("text") or x["headline"],(76,542,1524,628),29,19,"regular","#F4EFE4")
    d.text((57,669),"PİYASA ETKİSİ  /  UZMAN DEĞERLENDİRMESİ",font=font(28,"bold"),fill=gold,anchor="lt")
    products=x["products"]
    gap=22
    width=(1504-gap*(len(products)-1))//len(products)
    for index,product in enumerate(products):
        left=48+index*(width+gap)
        right=left+width
        direction=product["direction"]
        tone={"yükseliş":"#71E5B1","düşüş":"#FF9393","belirsiz":"#F4C675"}[direction]
        arrow={"yükseliş":"↑","düşüş":"↓","belirsiz":"↔"}[direction]
        d.rounded_rectangle((left,718,right,1032),radius=22,fill="#162D38",outline="#395360",width=2)
        d.rounded_rectangle((left+20,740,left+92,812),radius=14,fill="#233E4A")
        d.text((left+56,776),arrow,font=font(44,"bold"),fill=tone,anchor="mm")
        typeset(d,product["asset"],(left+106,745,right-18,811),35,20,"bold",paper,True)
        d.text((left+22,831),{"yükseliş":"YUKARI YÖNLÜ","düşüş":"AŞAĞI YÖNLÜ","belirsiz":"KARIŞIK / BELİRSİZ"}[direction],font=font(21,"bold"),fill=tone,anchor="lt")
        d.line((left+22,870,right-22,870),fill="#395360",width=2)
        d.text((left+22,886),"NEDEN?",font=font(19,"bold"),fill=gold,anchor="lt")
        typeset(d,product["reason"],(left+22,916,right-22,1012),28,18,"regular",paper)
    d.rounded_rectangle((48,1052,1552,1145),radius=17,fill="#203640")
    typeset(d,x["question"],(75,1063,1525,1132),29,20,"bold",paper,True)
    d.text((57,1171),"Koşullu piyasa değerlendirmesi • Kesin yön veya getiri garantisi değildir.",font=font(19,"regular"),fill="#B2C2C5",anchor="lt")
    im.save(path)
    return path
