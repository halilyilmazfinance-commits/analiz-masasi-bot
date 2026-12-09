"""1600×900 branded card. Refuse any element that does not fit."""
from datetime import datetime
from functools import lru_cache
from math import cos, sin, pi
import re
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont
from graphics import THEMES
from post_format import DIRECTIONS, FormatError


def draw_hero(d, headline, style, accent, font):
    # A wireframe globe and editorial illustrations carry no numerical data.
    cx, cy, radius = 1370, 235, 114
    for width in (228, 160, 78):
        d.ellipse((cx-width//2, cy-radius, cx+width//2, cy+radius), outline="#355268", width=2)
    for height in (50, 124):
        d.ellipse((cx-radius, cy-height//2, cx+radius, cy+height//2), outline="#355268", width=2)
    for degree in range(0, 360, 10):
        angle = degree*pi/180
        length = 9 if degree % 30 == 0 else 4
        d.line([(cx+int(r*cos(angle)), cy+int(r*sin(angle))) for r in (126, 126+length)],
               fill="#617584", width=2)
    if re.search(r"petrol|brent|doğal gaz|opec", headline, re.I):
        style = "energy"
    elif re.search(r"altın|gümüş|maden|ham madde|bakır", headline, re.I):
        style = "metal"
    elif re.search(r"bitcoin|kripto", headline, re.I):
        style = "coin"
    elif re.search(r"merkez bankası|\\bfed\\b|faiz kararı", headline, re.I):
        style = "bank"
    light, shadow = "#F8E7BE", "#866637"
    if style == "metal":
        for x, y in [(cx-82,cy+5),(cx-2,cy+5),(cx-45,cy-34)]:
            d.polygon([(x,y+32),(x+13,y),(x+72,y),(x+84,y+32)],fill=accent)
            d.polygon([(x+13,y),(x+30,y-13),(x+87,y-13),(x+72,y)],fill=light)
            d.polygon([(x+72,y),(x+87,y-13),(x+99,y+17),(x+84,y+32)],fill=shadow)
    elif style == "bank":
        d.polygon([(cx-95,cy-26),(cx,cy-77),(cx+95,cy-26)],fill=accent)
        d.line((cx-62,cy-33,cx,cy-64,cx+62,cy-33),fill=light,width=3)
        for x in range(cx-68,cx+69,40):
            d.rectangle((x,cy-16,x+18,cy+42),fill=accent)
            d.line((x+4,cy-13,x+4,cy+38),fill=light,width=3)
        for y,w in [(cy+45,82),(cy+56,94)]:
            d.rectangle((cx-w,y,cx+w,y+7),fill=accent)
    elif style == "energy":
        d.rounded_rectangle((cx-50,cy-60,cx+50,cy+58),radius=13,fill="#93582D",outline=accent,width=4)
        for y in (cy-56,cy-22,cy+24,cy+52):
            d.ellipse((cx-50,y-8,cx+50,y+8),outline=accent,width=4)
        d.polygon([(cx,cy-17),(cx-12,cy+4),(cx,cy+12),(cx+12,cy+4)],fill=light)
    else:
        symbol = {"coin":"BTC","alert":"!","question":"?","compare":"≷","fork":"Y",
                  "book":"i","arrows":"⇄","update":"↻"}.get(style,"%")
        d.ellipse((cx-68,cy-65,cx+70,cy+72),fill=shadow)
        d.ellipse((cx-70,cy-70,cx+64,cy+64),fill="#182D40",outline=accent,width=7)
        d.ellipse((cx-58,cy-58,cx+52,cy+52),outline=accent,width=2)
        d.text((cx-3,cy-4),symbol,font=font(38 if symbol=="BTC" else 60,True),fill=light,anchor="mm")


def render_card(item,x,path="news.png"):
    im=Image.new("RGB",(1600,900),"#091625")
    d=ImageDraw.Draw(im)
    label,accent,_,style=THEMES.get(x.get("category"),THEMES["macro"])
    @lru_cache(maxsize=96)
    def font(n,bold=False):
        name="DejaVuSans"+("-Bold" if bold else "")+".ttf"
        return ImageFont.truetype(name,n)
    def fit(text,box,size,minimum,bold=False,color="white"):
        left,top,right,bottom=box
        for n in range(size,minimum-1,-1):
            f=font(n,bold)
            lines=[""]
            for word in text.split():
                combined=(lines[-1]+" "+word).strip()
                if lines[-1] and d.textlength(combined,font=f)>right-left:
                    lines.append(word)
                else: lines[-1]=combined
            if len(lines)*(n+7)<=bottom-top and all(d.textlength(line,font=f)<=right-left for line in lines):
                for index,line in enumerate(lines):
                    d.text((left,top+index*(n+7)),line,font=f,fill=color,anchor="lt")
                return
        raise FormatError("Görsel kutusuna sığmayan metin")
    for y in range(370):
        t = 1-y/370
        d.line((0,y,1599,y),fill=(int(10+12*t),int(24+15*t),int(38+19*t)))
    d.rectangle((0,0,1599,10),fill="#E7C47C")
    d.text((65,51),"ANALİZ MASASI",font=font(40,True),fill="#E7C47C",anchor="lt")
    fit(label,(600,48,1170,110),28,23,True,accent)
    d.text((1530,53),"★"*x["stars"]+"  /  3",font=font(30,True),fill=accent,anchor="rt")
    d.line((65,123,1535,123),fill="#536779",width=2)
    draw_hero(d, x["headline"], style, accent, font)
    fit(x["headline"],(65,149,1190,337),64,36,True)
    d.text((66,350),"ÜRÜNLERE OLASI ETKİ",font=font(22,True),fill="#E7C47C",anchor="lt")
    products=x["products"]
    height=(313-(len(products)-1)*9)//len(products)
    for index,row in enumerate(products):
        top=390+index*(height+9)
        direction=row["direction"]
        color={"yükseliş":"#4BD9A0","düşüş":"#FF8E8E","belirsiz":"#E7C47C"}[direction]
        d.rounded_rectangle((65,top,1535,top+height),radius=15,fill="#172B40")
        d.line((465,top+14,465,top+height-14),fill="#41556A",width=2)
        d.rectangle((68,top+12,74,top+height-12),fill=color)
        middle = top + height//2
        fit(row["asset"],(100,middle-40,445,middle+4),35,24,True)
        fit(DIRECTIONS[direction]+" "+direction.replace("i","İ").upper(),(100,top+height//2,455,top+height-5),23,18,True,color)
        inset = max(12, (height-120)//2)
        fit(row["reason"],(485,top+inset,1500,top+height-inset+7),38,22)
    d.rounded_rectangle((65,716,1535,800),radius=14,fill="#213448")
    d.text((108,757),"?",font=font(40,True),fill=accent,anchor="mm")
    fit(x["question"],(150,727,1505,798),31,23,True)
    d.line((65,807,1535,807),fill="#536779",width=2)
    stamp=datetime.fromtimestamp(item["stamp"],ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y %H:%M TSİ")
    fit("Kaynak • "+item["source"],(65,836,725,885),25,20,color="#BCC9D8")
    d.text((1530,839),stamp,font=font(24),fill="#BCC9D8",anchor="rt")
    im.save(path)
    return path
