# SPDX-License-Identifier: GPL-3.0-or-later
"""Front cover compositor. All measurements are fractions of the trim size."""
import io
import os
from functools import lru_cache


def luminance(rgb):
    def linear(c):
        return c/3294.6 if c<=10 else ((c/255+.055)/1.055)**2.4
    return sum(linear(c)*w for c,w in zip(rgb,(.2126,.7152,.0722)))


PANELS = {"classic":(.115,.19,.885,.52), "editorial":(0,.51,1,.862),
          "modern":(0,0,1,1), "photo":(0,0,1,1)}


def compose(size, fonts, bg, ink, author, title, subtitle, publisher, art, style,
            frame="single", zoom=1, pan_x=.5, pan_y=.5, brightness=1, info=None):
    from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance
    W,H=size
    classic=style=="classic"
    studio=style in ("editorial","modern")
    if style!="type" and (style not in PANELS or not art):
        raise ValueError("An illustration is required")
    img=Image.new("RGB",size,bg)
    draw=ImageDraw.Draw(img)
    light=luminance(bg)>.19
    accent=(167,64,39) if light else (240,171,105)
    def mix(x,y,t):
        return tuple(round(a+(b-a)*t) for a,b in zip(x,y))
    def rule(x,y,z,color,weight=.002):
        draw.line((x*W,y*H,z*W,y*H),fill=color,width=max(1,round(W*weight)))

    @lru_cache(maxsize=32)
    def font(face,px):
        filename="EBGaramond-"+face+".ttf"
        try:
            return ImageFont.truetype(os.path.join(fonts,filename),px)
        except OSError:
            return ImageFont.truetype("DejaVuSerif.ttf",px)

    def label(value,y0,y1,maximum,face="Regular",track=0):
        words=(value or "").split()
        if not words:
            return
        width=W*(.78 if classic or style=="type" else .81)
        height=H*(y1-y0)
        def layout(px):
            f=font(face,px)
            spacing=px*track
            @lru_cache(maxsize=400)
            def measure(t):
                if spacing:
                    return sum(f.getlength(c) for c in t)+spacing*(len(t)-1)
                return f.getlength(t)
            lines=[]
            line=""
            for word in words:
                trial=(line+" "+word).strip()
                if measure(trial)>width:
                    if not line or measure(word)>width:
                        return None
                    lines.append(line)
                    line=word
                else:
                    line=trial
            lines.append(line)
            # Balance neighbouring lines without splitting words.
            for i in range(len(lines)-1,0,-1):
                while " " in lines[i-1]:
                    rest,last=lines[i-1].rsplit(" ",1)
                    extended=last+" "+lines[i]
                    if measure(extended)>width or abs(measure(rest)-measure(extended))>=abs(measure(lines[i-1])-measure(lines[i])):
                        break
                    lines[i-1],lines[i]=rest,extended
            boxes=[f.getbbox(t) for t in lines]
            step=max(px*1.04,max(b[3]-b[1] for b in boxes)+.07*px)
            h=step*(len(lines)-1)+boxes[-1][3]-boxes[0][1]
            if h>height:
                return None
            return f,spacing,lines,step,h,boxes[0][1],measure
        low,high=1,max(1,round(W*maximum))
        best=None
        while low<=high:
            mid=(low+high)//2
            data=layout(mid)
            if data is None:
                high=mid-1
            else:
                best=data
                low=mid+1
        if not best:
            raise ValueError("Text does not fit")
        f,spacing,lines,step,h,top,measure=best
        y=(y0+y1)*H/2-h/2-top
        for line in lines:
            x=.095*W if studio else (W-measure(line))/2
            if spacing:
                for c in line:
                    draw.text((x,y),c,fill=ink,font=f)
                    x+=f.getlength(c)+spacing
            else:
                draw.text((x,y),line,fill=ink,font=f)
            y+=step

    if style in PANELS:
        x0,y0,x1,y1=PANELS[style]
        x,y,r,b=round(W*x0),round(H*y0),round(W*x1),round(H*y1)
        w,h=r-x,b-y
        try:
            with Image.open(io.BytesIO(art)) as source:
                pic=ImageOps.exif_transpose(source)
                zoom=max(1.,min(4.,zoom))
                scale=max(w/pic.width,h/pic.height)*zoom
                cw,ch=w/scale,h/scale
                left=max(0,pic.width-cw)*max(0,min(1,pan_x))
                top=max(0,pic.height-ch)*max(0,min(1,pan_y))
                box=(left,top,min(pic.width,left+cw),min(pic.height,top+ch))
                crop=pic.convert("RGBA").resize((w,h),Image.Resampling.LANCZOS,box=box)
                if info is not None:
                    info["scale"]=scale
                crop=ImageEnhance.Brightness(crop).enhance(max(.3,min(1.7,brightness)))
                img.paste(crop,(x,y),crop)
        except Image.DecompressionBombError as exc:
            raise ValueError("Oversized picture") from exc
        if style=="modern":
            # A solid title panel over the top of the full-page photograph.
            draw.rectangle((0,0,W,.435*H),fill=bg)
            draw.rectangle((0,.90*H,W,H),fill=bg)
            rule(.095,.157,.21,accent,.005)
        if style=="photo":
            # Vary the veil vertically and leave the middle of the photo clear.
            veil=(0,0,0) if luminance(ink)>.45 else (255,255,255)
            mask=Image.new("L",(1,H))
            mask.putdata([round(184*max(0,min(1,(.54-j/H)/.115,(1-j/H)*20),
                                         min(1,(j/H-.73)/.15))) for j in range(H)])
            img.paste(veil,(0,0,W,H),mask.resize((W,H)))
    if classic or style=="type":
        border="double" if classic else frame
        pads={"none":(),"single":(.05,),"double":(.042,.053),"literary":(.05,)}
        for pad in pads[border]:
            draw.rectangle((pad*W,pad*W,W-pad*W,H-pad*W),outline=mix(bg,ink,.68),
                           width=max(1,round(W*(.0028 if pad==.042 else .0016))))
        if border=="literary":
            for y in (.232,.775):
                rule(.338,y,.463,accent,.0014)
                rule(.537,y,.662,accent,.0014)
                for i in (-1,0,1):
                    cx,cy=(.5+.017*i)*W,y*H
                    r=.006*W if i else .011*W
                    draw.polygon([(cx-r,cy),(cx,cy-1.42*r),(cx+r,cy),(cx,cy+1.42*r)],fill=accent)
    if style=="editorial":
        rule(.095,.06,.905,ink,.003)
    label((author or "").upper(),.087,.146,.042,"Regular",.13)
    if publisher:
        label((publisher or "").upper(),.907,.944,.029,"Regular",.125)
    if style=="type":
        label(title,.27,.54 if subtitle else .666,.14,"Bold")
        if subtitle:
            label(subtitle,.578,.69,.052,"Italic")
    elif classic:
        draw.rectangle((.115*W,.19*H,.885*W,.52*H),outline=mix(bg,ink,.6),width=max(1,round(W*.002)))
        label(title,.555,.758 if subtitle else .851,.116,"Bold")
        if subtitle:
            label(subtitle,.771,.85,.046,"Italic")
        if publisher:
            rule(.442,.882,.558,ink)
    else:
        end=.478 if style=="editorial" else .407
        label(title,.178,end-.082 if subtitle else end,.128,"Bold")
        if subtitle:
            label(subtitle,end-.068,end,.044,"Italic")
    return img
