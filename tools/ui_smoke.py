"""Exercise real Tk screens and capture reproducible UI screenshots under Xvfb."""
import sys, time, tempfile
from pathlib import Path
from tkinter import messagebox
from PIL import ImageGrab
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"screenshots"
OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/"ErvaPDF"))
sys.path.insert(0,str(ROOT/"ErvaBelge"))
import ervapdf, ervabelge
errors=[]
messagebox.showerror=lambda title,msg:errors.append(str(msg))
def snapshot(app,name):
    app.update_idletasks(); app.update()
    x,y=app.winfo_rootx(),app.winfo_rooty()
    ImageGrab.grab(bbox=(x,y,x+app.winfo_width(),y+app.winfo_height())).save(OUT/name)
def wait(app,predicate,seconds=12):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        app.update(); time.sleep(.035)
        if predicate():return
    raise AssertionError("UI did not reach expected state: "+str(errors))
with tempfile.TemporaryDirectory() as temp:
    src=Path(temp)/"Ornek-belge.pdf"
    c=canvas.Canvas(str(src))
    for i in range(2):
        c.setFillColor(HexColor("#007F82")); c.rect(45,730,505,55,fill=1,stroke=0)
        c.setFillColor(HexColor("#FFFFFF")); c.setFont("Helvetica-Bold",21); c.drawString(65,750,"ERVA TOOLS  /  DEMO")
        c.setFillColor(HexColor("#17333D")); c.setFont("Helvetica-Bold",22); c.drawString(45,680,"Sample document")
        c.setFont("Helvetica",12); c.drawString(45,645,f"Offline PDF preview  |  Page {i+1} of 2")
        for y in range(590,320,-48):
            c.setFillColor(HexColor("#E3F5F2")); c.rect(45,y,505,36,fill=1,stroke=0)
            c.setFillColor(HexColor("#17333D")); c.drawString(60,y+12,"Example row - local data only")
        c.showPage()
    c.save()
    pdf=ervapdf.App(); pdf.geometry("1280x810+10+10"); pdf.update()
    pdf.paths=[src]; pdf.refresh(0); pdf.update()
    assert pdf.doc and len(pdf.doc)==2
    pdf.move(1); assert pdf.page==1
    pdf.move(-1); pdf.zoom_by(.15); pdf.zoom_by(-.15)
    for op in ervapdf.OPS:
        pdf.set_op(op); pdf.update()
        assert pdf.output.winfo_ismapped(),op
        assert pdf.output.winfo_width()>100,op
        assert all(w.winfo_ismapped() for w in pdf.fields.winfo_children()),op
        assert pdf.tree.winfo_ismapped(),op
        assert pdf.tree.winfo_height()>=58,(op,pdf.tree.winfo_height())
    pdf.set_op("merge"); pdf.update(); snapshot(pdf,"ErvaPDF.png")
    pdf.set_op("export"); pdf.update(); snapshot(pdf,"ErvaPDF-convert.png")
    pdf.close()
    belge=ervabelge.App(); belge.geometry("1240x790+10+10"); belge.update()
    belge.add(list(ervabelge.read_documents([ROOT/"ErvaBelge/examples/ornek-fatura.xml",ROOT/"ErvaBelge/examples/ornek-berat.xml"])))
    wait(belge,lambda:belge.current is not None and not belge.busy)
    assert belge.pdf and len(belge.pdf)>0
    snapshot(belge,"ErvaBelge.png")
    belge.tree.selection_set("1")
    wait(belge,lambda:belge.current is not None and belge.current[0]==1 and not belge.busy)
    snapshot(belge,"ErvaBelge-berat.png")
    belge.pdf.close(); belge.destroy()
assert not errors,errors
print("Both desktop screens, all PDF tool settings, page navigation, invoice and ledger previews passed.")
