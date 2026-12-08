from PIL import Image, ImageDraw, ImageFont

THEMES={
"breaking":("SON DAKİKA","#FF7878","!","alert"),
"macro":("EKONOMİK VERİ","#4BD9A0","%","bars"),
"centralbank":("MERKEZ BANKALARI","#E7C47C","MB","bank"),
"turkey":("TÜRKİYE EKONOMİSİ","#FF7878","TR","bank"),
"metals":("ALTIN & GÜMÜŞ","#E7C47C","Au","metal"),
"energy":("ENERJİ PİYASASI","#F5AB65","WTI","energy"),
"crypto":("KRİPTO GÜNDEMİ","#F6B94B","BTC","coin"),
"equities":("BORSA & FONLAR","#4BD9A0","B","bars"),
"impact":("PİYASA ETKİSİ","#90C7FF","ETKİ","arrows"),
"question":("ANALİZ MASASI SORUYOR","#C6A8FF","?","question"),
"education":("FİNANS REHBERİ","#4BD9A0","i","book"),
"comparison":("BEKLENTİ VE SONUÇ","#90C7FF","VS","compare"),
"scenario":("SENARYO ANALİZİ","#E7C47C","A/B","fork"),
"update":("PİYASA GÜNCELLEMESİ","#BCC9D8","↻","update")}

def render(headline,source,score,path="news.png",category="macro", series="", stamp=None, stars=None, fact="", impact=""):
    label,accent,symbol,style=THEMES.get(category,THEMES["macro"])
    im=Image.new("RGB",(1600,900),"#091625")
    d=ImageDraw.Draw(im)
    def f(n,b=False):
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if b else "")+".ttf",n)
    d.rectangle((45,45,1555,855),outline="#E7C47C",width=3)
    d.rectangle((70,70,1530,190),fill="#172B40")
    d.text((105,102),"ANALİZ MASASI",font=f(52,True),fill="#E7C47C")
    d.text((1340,112),"★★★" if (stars or (3 if score>=90 else 2))==3 else "★★",font=f(36),fill=accent)
    d.rectangle((100,225,1100,290),fill=accent)
    d.text((122,237),label,font=f(32,True),fill="#091625")
    x,y=1300,470
    d.rounded_rectangle((1130,315,1500,690),radius=32,fill="#172B40",outline=accent,width=3)
    if style in ("coin","update","question","alert"):
        d.ellipse((x-115,y-115,x+115,y+115),outline=accent,width=9)
    elif style=="bank":
        d.polygon([(x-125,y-65),(x,y-145),(x+125,y-65)],fill=accent)
        for a in (-80,0,80): d.rectangle((x+a-15,y-45,x+a+15,y+75),fill=accent)
        d.rectangle((x-120,y+85,x+120,y+103),fill=accent)
    elif style=="metal":
        for dx,dy in [(-55,40),(55,40),(0,-45)]:
            d.polygon([(x+dx-65,y+dy+40),(x+dx-45,y+dy-35),(x+dx+45,y+dy-35),(x+dx+65,y+dy+40)],fill=accent)
    elif style=="energy":
        d.rounded_rectangle((x-75,y-115,x+75,y+115),radius=25,outline=accent,width=12)
        for dy in (-50,50): d.line((x-70,y+dy,x+70,y+dy),fill=accent,width=9)
    elif style=="book":
        d.rectangle((x-115,y-95,x-5,y+95),outline=accent,width=8)
        d.rectangle((x+5,y-95,x+115,y+95),outline=accent,width=8)
    elif style=="compare":
        d.rectangle((x-125,y-90,x-15,y+90),outline=accent,width=8)
        d.rectangle((x+15,y-90,x+125,y+90),outline=accent,width=8)
    elif style in ("fork","arrows"):
        d.line((x-100,y+80,x,y,x+95,y-90),fill=accent,width=10)
        d.line((x,y,x+95,y+90),fill=accent,width=10)
    else:
        # Abstract equal-height columns, not a price or economic chart.
        for dx in (-80,0,80): d.rectangle((x+dx-22,y-70,x+dx+22,y+70),outline=accent,width=8)
    d.text((1315,630),symbol,font=f(33,True),fill=accent,anchor="mm")
    for size in range(57,29,-2):
        font=f(size,True); lines=[]; line=""
        for word in str(headline).split():
            candidate=(line+" "+word).strip()
            if d.textlength(candidate,font=font)>980:
                if line: lines.append(line)
                line=word
            else: line=candidate
        if line: lines.append(line)
        if len(lines)<=6 and all(d.textlength(v,font=font)<=980 for v in lines) and len(lines)*(size+17)<=390: break
    else: raise ValueError("Headline too long")
    for i,line in enumerate(lines):
        d.text((105,330+i*(size+17)),line,font=font,fill="white")
    # Keep evidence panels below the measured title block.
    bottom=330+len(lines)*(size+17)
    if bottom<575:
        for idx,(caption,value) in enumerate([("VERİ",fact),("PİYASA KANALI",impact)]):
            if not value: continue
            left=100+idx*505
            d.rounded_rectangle((left,578,left+480,707),radius=14,fill="#172B40")
            d.text((left+18,590),caption,font=f(19,True),fill=accent)
            body=f(22)
            rows=[""]
            for word in value.split():
                candidate=(rows[-1]+" "+word).strip()
                if d.textlength(candidate,font=body)>442: rows.append(word)
                else: rows[-1]=candidate
            if len(rows)<=3 and all(d.textlength(line,font=body)<=442 for line in rows):
                for n,line in enumerate(rows): d.text((left+18,620+n*26),line,font=body,fill="white")
    if stamp:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        clock=datetime.fromtimestamp(stamp,ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y  %H:%M TSİ")
        d.text((1500,765),clock,font=f(26),fill="#BCC9D8",anchor="ra")
    if series:
        d.text((1500,805),str(series)[:32],font=f(26,True),fill=accent,anchor="ra")
    d.line((100,730,1500,730),fill="#E7C47C",width=2)
    d.text((105,750),"Kaynak: "+str(source)[:65],font=f(27),fill="#BCC9D8")
    d.text((105,800),"Gündemi Anla, Piyasayı Takip Et.",font=f(26),fill="#E7C47C")
    im.save(path)
    return path
