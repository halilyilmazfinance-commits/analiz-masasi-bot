"""1600×900 branded card. Refuse any element that does not fit."""
from datetime import datetime
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont
from graphics import THEMES
from post_format import DIRECTIONS, FormatError


def render_card(item,x,path="news.png"):
    im=Image.new("RGB",(1600,900),"#091625")
    d=ImageDraw.Draw(im)
    label,accent,_,_=THEMES.get(x.get("category"),THEMES["macro"])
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
    d.rectangle((0,0,1599,10),fill="#E7C47C")
    d.text((65,51),"ANALİZ MASASI",font=font(40,True),fill="#E7C47C",anchor="lt")
    fit(label,(600,48,1170,110),28,23,True,accent)
    d.text((1530,53),"★"*x["stars"]+"  /  3",font=font(30,True),fill=accent,anchor="rt")
    d.line((65,123,1535,123),fill="#536779",width=2)
    fit(x["headline"],(65,157,1510,337),64,36,True)
    d.text((66,350),"ÜRÜNLERE OLASI ETKİ",font=font(22,True),fill="#E7C47C",anchor="lt")
    products=x["products"]
    height=(313-(len(products)-1)*9)//len(products)
    for index,row in enumerate(products):
        top=390+index*(height+9)
        direction=row["direction"]
        color={"yükseliş":"#4BD9A0","düşüş":"#FF8E8E","belirsiz":"#E7C47C"}[direction]
        d.rounded_rectangle((65,top,1535,top+height),radius=15,fill="#172B40")
        d.rectangle((68,top+12,74,top+height-12),fill=color)
        fit(row["asset"],(100,top+14,445,top+height//2+10),35,24,True)
        fit(DIRECTIONS[direction]+" "+direction.replace("i","İ").upper(),(100,top+height//2,455,top+height-5),23,18,True,color)
        fit(row["reason"],(485,top+12,1500,top+height-5),32,22)
    fit(x["question"],(66,730,1510,798),31,23,True)
    d.line((65,807,1535,807),fill="#536779",width=2)
    stamp=datetime.fromtimestamp(item["stamp"],ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y %H:%M TSİ")
    fit("Kaynak • "+item["source"],(65,836,725,885),25,20,color="#BCC9D8")
    d.text((1530,839),stamp,font=font(24),fill="#BCC9D8",anchor="rt")
    im.save(path)
    return path
