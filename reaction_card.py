from impact_card import Image,ImageOps,ImageDraw,font,typeset
from datetime import datetime
from zoneinfo import ZoneInfo

def reaction_card(event,path,asset="BIST 100",example=False):
    from public_copy import clean
    if not clean(event["headline"]): raise ValueError("Yayın dili")
    row=event["observed"][asset]
    assert row["end"]-row["start"]==1800 and row["start"]>=event["time"]
    clock=lambda t:datetime.fromtimestamp(t,ZoneInfo("Europe/Istanbul")).strftime("%H:%M")
    num=lambda x:f"{x:,.2f}".translate(str.maketrans(",.",".,"))
    pct=lambda x:("+" if x>0 else "−" if x<0 else "")+"%"+("%.2f"%abs(x)).replace(".",",")
    bist=asset=="BIST 100"
    unit="puan" if bist else "fiyat"
    if not bist:
        precision=5 if asset in ("USDTRY","USDJPY","EURTRY","GBPUSD","EURUSD") else 2
        num=lambda x:f"{x:,.{precision}f}".translate(str.maketrans(",.",".,"))
    bg="#08192B";white="#FAF7EB";muted="#B6CAD9";gold="#F6C36D"
    green="#5DE2B4" if row["change"]>=0 else "#FF8B82"
    im=Image.new("RGB",(1600,1200),bg)
    photo=ImageOps.fit(Image.open("istanbul-finans.png").convert("RGB"),(1600,442))
    mask=Image.new("L",(1600,1))
    mask.putdata([int(245-170*min(1,max(0,(x-430)/1050))) for x in range(1600)])
    photo.paste(Image.new("RGB",photo.size,bg),(0,0),mask.resize(photo.size))
    im.paste(photo,(0,84))
    d=ImageDraw.Draw(im)
    def label(x,y,t,size=26,color=white,style="bold",anchor="lt"):
        d.text((x,y),t,font=font(size,style),fill=color,anchor=anchor)
    for i,h in enumerate((13,24,36)):
        d.rectangle((60+13*i,57-h,67+13*i,57),fill=gold)
    label(119,29,"ANALİZ MASASI",29)
    label(1538,30,datetime.fromtimestamp(row["end"],ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y  /  %H:%M TSİ"),25,muted,"regular","rt")
    label(62,137,("BORSA İSTANBUL" if bist else "PİYASALAR")+("    /    HAFTANIN ÖRNEĞİ" if example else "    /    GÜN İÇİ TAKİP"),26,gold)
    typeset(d,asset,(57,186,1490,302),84,44,"display",white)
    label(60,318,"30 dakikada yüzde değişim" if example else "Yayın sonrası 30 dakika",48)
    if not example and bist and event.get("facts") and event["facts"][0][0]=="Açılış" and len(event["facts"])>=2:
        label(62,412,"Önceki kapanışa göre açılış",27,muted,"regular")
        label(62,460,event["facts"][0][1]+" puan    "+event["facts"][1][1],32)
    else:
        typeset(d,event["headline"],(60,393,1410,513),32,21,"bold",white,True)
    d.rounded_rectangle((57,556,1543,815),radius=26,fill="#112D45")
    for i,(head,val,sub) in enumerate([(clock(row["start"])+" TSİ",num(row["first"]),"İlk ölçüm  /  "+unit+""),(clock(row["end"])+" TSİ",num(row["last"]),"Son ölçüm  /  "+unit+""),("30 DAKİKADA",pct(row["change"]),num(abs(row["last"]-row["first"]))+(" puan " if bist else " ")+("artış" if row["change"]>0 else "düşüş" if row["change"]<0 else "değişim"))]):
        x=104+490*i
        if i:d.line((x-48,598,x-48,773),fill="#32536B",width=2)
        label(x,602,head,26,gold)
        typeset(d,val,(x,653,x+420,744),60,30,"bold",green if i==2 else white)
        label(x,752,sub,26,muted,"regular")
    label(60,865,"HESAPLAMA" if example else "HAREKET NASIL OKUNMALI?",26,gold)
    change="yükseldi" if row["change"]>0 else "geriledi" if row["change"]<0 else "değişmedi"
    typeset(d,"Son kapanışı ilk kapanışa bölün. Sonuçtan 1 çıkarıp 100 ile çarpın. Bu oran ölçülen fiyat hareketini gösterir. Haberin tek başına bu harekete yol açtığını göstermez." if example else ("Endeks ölçüm aralığında "+change+". Hareketin genele yayılıp yayılmadığını anlamak için yükselen ve düşen hisse sayıları ile sektörlerin işlem hacmi birlikte izlenmeli." if bist else asset+" ölçüm aralığında "+change+". İlk kapanış "+num(row["first"])+", son kapanış "+num(row["last"])+". "),(58,915,1536,1080),38,30,"regular",white)
    d.line((60,1100,1540,1100),fill="#32536B",width=2)
    label(60,1139,"Haber  /  "+event["source"]+"      •      Dakikalık kapanışlar  /  "+row["provider"],24,muted,"regular")
    label(1540,1139,"YAYIN  "+clock(event["time"])+" TSİ",24,gold,"bold","rt")
    im.save(path)
