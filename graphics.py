from PIL import Image, ImageDraw, ImageFont

def render(headline, source, score, path="news.png"):
    im=Image.new("RGB",(1600,900),"#091625")
    d=ImageDraw.Draw(im)
    def font(n,bold=False):
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",n)
    d.rectangle((50,50,1550,850),outline="#E7C47C",width=4)
    d.rectangle((90,90,1510,210),fill="#172B40")
    d.text((120,120),"ANALİZ MASASI",font=font(58,True),fill="#E7C47C")
    d.text((120,250),"EKONOMİ GÜNDEMİ  "+("★★★" if score>=90 else "★★"),font=font(35,True),fill="#E7C47C")
    f=font(58,True)
    lines=[]
    line=""
    for word in headline.split():
        candidate=(line+" "+word).strip()
        if d.textlength(candidate,font=f)>1340:
            if line: lines.append(line)
            line=word
        else: line=candidate
    if line: lines.append(line)
    if len(lines)>5 or any(d.textlength(x,font=f)>1340 for x in lines):
        raise ValueError("Headline does not fit")
    for i,line in enumerate(lines):
        d.text((120,330+i*78),line,font=f,fill="white")
    d.text((120,755),"Kaynak: "+source,font=font(27),fill="#BCC9D8")
    d.text((120,800),"Gündemi Anla, Piyasayı Takip Et.",font=font(26),fill="#E7C47C")
    im.save(path)
    return path
