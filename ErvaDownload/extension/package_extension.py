from pathlib import Path
import json,zipfile
root=Path(__file__).resolve().parent
out=root.parent/"packages";out.mkdir(exist_ok=True)
for kind in ("chromium","firefox"):
    source=root/kind
    m=json.loads((source/"manifest.json").read_text(encoding="utf-8"))
    assert m["version"]=="1.0.3" and "nativeMessaging" in m["permissions"]
    with zipfile.ZipFile(out/f"ErvaDownload-Extension-{kind}-1.0.3.zip","w",zipfile.ZIP_DEFLATED) as z:
        for p in source.iterdir():
            if p.is_file():z.write(p,p.name)
        z.write(root.parent/"branding/app.png","icon.png")
        z.write(root/"README.md","README.md")
