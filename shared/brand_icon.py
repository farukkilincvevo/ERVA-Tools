"""Original ERVA application icon artwork, generated at build time."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw
PALETTE={"ErvaPDF":"#c24148","ErvaBelge":"#087e83","ErvaExcel":"#167347","ErvaOCR":"#7553ad","ErvaFatura":"#ae6a20","ErvaPC":"#315d9d","ErvaBackup":"#146d88","ErvaDownload":"#087e83","ErvaTransfer":"#099e93","ErvaArsiv":"#166875","ErvaServer":"#286091","ErvaTools-Manager":"#0D8E83"}
def create(app,directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    s=512;im=Image.new("RGBA",(s,s));d=ImageDraw.Draw(im)
    c=PALETTE[app];d.rounded_rectangle((24,24,488,488),radius=110,fill=c)
    d.rounded_rectangle((55,55,457,457),radius=88,outline="#ffffff",width=6)
    white="#ffffff";light="#c9f4eb"
    def line(points,width=25,fill=white):d.line(points,fill=fill,width=width,joint="curve")
    if app=="ErvaServer":
        for y in (145,237,329):
            d.rounded_rectangle((122,y,389,y+70),radius=18,outline=white,width=18)
            d.ellipse((152,y+25,174,y+47),fill=light)
            d.ellipse((192,y+25,214,y+47),fill=light)
            line([(257,y+36),(354,y+36)],11,light)
    elif app=="ErvaTools-Manager":
        for y in (145,258):
            for x in (135,251):
                d.rounded_rectangle((x,y,x+96,y+95),radius=22,outline=white,width=18)
        d.ellipse((352,322,404,374),outline=light,width=14)
        line([(376,294),(376,318)],12,light)
        line([(376,376),(376,401)],12,light)
        line([(323,347),(348,347)],12,light)
        line([(404,347),(424,347)],12,light)
    elif app=="ErvaArsiv":
        # Filing cabinet with three indexed drawers and a document.
        d.rounded_rectangle((120,124,390,388),radius=25,outline=white,width=22)
        for y in (204,278):
            line([(142,y),(365,y)],14,light)
        for y in (174,247,324):
            d.rounded_rectangle((220,y,300,y+22),radius=10,fill=white)
        d.rounded_rectangle((305,92,409,194),radius=13,fill="#ffffff")
        line([(327,122),(390,122)],10,"#166875")
    elif app=="ErvaTransfer":
        d.rounded_rectangle((125,128,264,310),radius=25,outline=white,width=22)
        d.rounded_rectangle((267,204,392,386),radius=25,outline=light,width=22)
        line([(178,230),(318,230)],23)
        line([(277,190),(320,230),(277,269)],21)
        line([(334,300),(202,300)],21,light)
        line([(242,261),(199,300),(242,339)],20,light)
    elif app=="ErvaDownload":
        line([(256,115),(256,320)],46);line([(150,225),(256,331),(362,225)],42);line([(139,350),(139,390),(373,390),(373,350)],24)
    elif app=="ErvaPC":
        d.rounded_rectangle((112,137,400,333),radius=22,outline=white,width=25);line([(190,390),(322,390)],25);line([(256,333),(256,390)],25);line([(142,260),(190,260),(220,205),(258,282),(285,230),(369,230)],15,light)
    elif app=="ErvaBackup":
        d.ellipse((140,126,372,212),outline=white,width=25);line([(140,170),(140,334)],25);line([(372,170),(372,334)],25);d.arc((140,287,372,374),0,180,fill=white,width=25);d.arc((140,212,372,298),0,180,fill=light,width=20)
    elif app=="ErvaOCR":
        for x,y,dx,dy in [(130,130,1,1),(382,130,-1,1),(130,382,1,-1),(382,382,-1,-1)]:line([(x+dx*75,y),(x,y),(x,y+dy*75)],25)
        line([(194,310),(256,175),(318,310)],28);line([(216,267),(296,267)],22,light)
    else:
        d.rounded_rectangle((137,104,375,408),radius=20,outline=white,width=24)
        if app=="ErvaExcel":
            for y in (190,250,310):line([(160,y),(352,y)],12,light)
            for x in (224,288):line([(x,165),(x,376)],12,light)
        elif app=="ErvaBelge":
            line([(218,191),(178,239),(218,287)],24);line([(294,191),(334,239),(294,287)],24);line([(277,180),(235,299)],18,light)
        elif app=="ErvaFatura":
            for y in (180,240,300):line([(174,y),(285,y)],16,light)
            line([(174,355),(339,355)],24)
        else:
            line([(176,183),(336,183)],18,light);line([(176,244),(336,244)],18,light);line([(176,305),(285,305)],18,light)
    im.save(directory/"app.png")
    im.save(directory/"app.ico",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    im.save(directory/"app.icns")
    return directory/("app.ico" if sys.platform=="win32" else "app.icns" if sys.platform=="darwin" else "app.png")
def version_resource(app,ver,directory):
    v=tuple(map(int,ver.split(".")))+(0,)
    p=Path(directory)/"version.txt"
    content=f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0,0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', 'ERVA Software Tools - Faruk KILINÇ'),
    StringStruct('FileDescription', {app!r}), StringStruct('FileVersion', {ver!r}),
    StringStruct('InternalName', {app!r}), StringStruct('OriginalFilename', {app+'.exe'!r}),
    StringStruct('ProductName', {app!r}), StringStruct('ProductVersion', {ver!r})
  ])]), VarFileInfo([VarStruct('Translation', [1033,1200])])]
)"""
    p.write_text(content,encoding="utf-8")
if __name__=="__main__":
    print(create(sys.argv[1],sys.argv[2]))
    if len(sys.argv)>3:version_resource(sys.argv[1],sys.argv[3],sys.argv[2])

