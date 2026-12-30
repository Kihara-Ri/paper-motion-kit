"""Local studio endpoint and CLI print bundle. No user-selected server paths over HTTP."""
import base64
import hashlib
import io
import json
import re
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from . import plans
from .optics import ASSETS, CARDS, SAMPLES, encode, expression, artwork, motions, settings


def print_file(path, s, layers, images, photo):
    w,h = s["width"],s["height"]
    pw,ph = (178,127) if photo else (210,297)
    pdf = Canvas(str(path),pagesize=(pw*mm,ph*mm),invariant=1)
    fixed = s["mode"]=="fixed"
    kinds = motions(s["mode"])
    for name,layer in layers.items():
        kind = kinds[int(name[-1])-1] if name.startswith("mask") else "print"
        pdf.scale(mm,mm)
        pdf.setFont("Helvetica",2.5)
        pdf.drawString(10,ph-6,f'Paper Motion Kit   /   {s["mode"]}   /   {name} ({kind})   /   {w} x {h} mm')
        pdf.setLineWidth(.15)
        pdf.line(pw/2-50,6,pw/2+50,6)
        for x in (pw/2-50,pw/2+50):
            pdf.line(x,5,x,7)
        pdf.drawString(pw/2+52,5,"100 mm")
        for cy in ([ph/2] if photo else [205.5,78.5]):
            pdf.saveState()
            pdf.translate((pw-w)/2,cy-h/2)
            for x,d in [(0,-1),(w,1)]:
                for y,e in [(0,-1),(h,1)]:
                    pdf.line(x+d,y,x+4*d,y)
                    pdf.line(x,y+e,x,y+4*e)
            if fixed and name=="interlaced":
                for i,im in enumerate(images):
                    pdf.saveState()
                    clip=pdf.beginPath()
                    for k in range(-51,52):
                        clip.rect(w/2+(k+(i-.5)/3)*s["pitch"],0,s["pitch"]/3,h)
                    pdf.clipPath(clip,stroke=0)
                    pdf.drawImage(ImageReader(artwork(im,layers["interlaced"].size,s)),0,0,w,h)
                    pdf.restoreState()
            else:
                picture = layer if layer.mode=="RGB" else layer.getchannel("A").point(lambda p:255-p)
                pdf.drawImage(ImageReader(picture),0,0,w,h)
            if kind=="rotate" or (kind=="print" and "rotate" in kinds):
                pdf.setStrokeColorRGB(.7,.7,.7)
                pdf.circle(w/2,h/2,.65)
                if kind=="rotate" or len(kinds)==1:
                    pdf.circle(w/2,h/2,min(w,h)/2-1)
            pdf.restoreState()
        pdf.showPage()
        if fixed:
            break
    pdf.save()


def calibration(path, s):
    """Use colour uniformity across each row to diagnose cumulative scale drift."""
    pdf = Canvas(str(path), pagesize=(210*mm,297*mm), invariant=1)
    pdf.scale(mm,mm)
    pdf.setFont("Helvetica-Bold",6)
    pdf.drawString(24,272,"Grid 145   /   Registration check")
    pdf.setFont("Helvetica",3.5)
    pdf.drawString(24,261,"Print at 100%. Slide the film until one colour fills a row from end to end.")
    for j,delta in enumerate((-.004,-.002,0,.002,.004)):
        y = 211-42*j
        pitch = s["pitch"] + delta
        pdf.setFillColorRGB(0,0,0)
        pdf.drawString(32.5,y+31,f"{pitch:.3f} mm"+("    /    PRESET" if not delta else ""))
        pdf.saveState()
        box=pdf.beginPath()
        box.rect(32.5,y,145,27)
        pdf.clipPath(box,stroke=0)
        for i,color in enumerate(("#e72525","#0076ea","#ffca00")):
            pdf.setFillColor(color)
            bars=pdf.beginPath()
            for k in range(-42,43):
                bars.rect(105+(k+(i-.5)/3)*pitch,y,pitch/3,27)
            pdf.drawPath(bars,fill=1,stroke=0)
        pdf.restoreState()
    pdf.setLineWidth(.2)
    pdf.line(32.5,22,132.5,22)
    for x in (32.5,132.5):
        pdf.line(x,20,x,24)
    pdf.drawString(136,21,"100 mm")
    pdf.showPage()
    pdf.save()


def bundle(out,s,images):
    layers=encode(s,images)
    for key,img in layers.items():
        img.save(out/(key+".png"),dpi=(600,600))
    print_file(out/"studio-A4.pdf",s,layers,images,False)
    if s["width"]<=160 and s["height"]<=105:
        print_file(out/"studio-2L.pdf",s,layers,images,True)
    if s["mode"]=="fixed":
        calibration(out/"grid-check.pdf",s)
    names=[]
    for i,im in enumerate(images):
        names.append(f"source-{i:02}.png")
        im.save(out/names[-1])
    job=dict(schema_version=1,mechanism="studio",settings=s,frames=names)
    (out/"studio.json").write_text(json.dumps(job,indent=2))
    manifest=dict(outputs={p.stem:p.name for p in out.iterdir()},project="Optical Studio",mechanism="studio",profile=s,
                  calibration_status="UNVERIFIED_PHYSICAL_SAMPLE",
                  output_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()})
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    return manifest


def load_image(source):
    with Image.open(source) as im:
        if im.width*im.height>16_000_000:
            raise ValueError("单帧请小于 1600 万像素")
        from PIL import ImageOps
        return ImageOps.exif_transpose(im).convert("RGBA")


BUILT_IN = ({f"{name}{i}.png" for name in SAMPLES for i in range(3)}
            | {f"cards/{card['no']}-{i}.png" for card in CARDS for i in range(3)})


def compile_project(project,base,out):
    s=settings(project.get("settings",{}))
    frames=project.get("frames")
    if frames is None:
        samples=project.get("samples",["train"])
        if any(v not in SAMPLES for v in samples):
            raise ValueError("未知样例")
        frames=[ASSETS/f"{sample}{i}.png" for sample in samples for i in range(3)]
    return bundle(out,s,[load_image(base/f) for f in frames])


def png(im):
    buf=io.BytesIO()
    im.save(buf,format="PNG",compress_level=1)
    return "data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode()


def read_job(data):
    s=settings(data["settings"])
    sources=data["frames"]
    if not isinstance(sources,list) or len(sources)!=s["count"]*len(motions(s["mode"])):
        raise ValueError("帧数与设置不一致")
    images=[]
    pixels=0
    for src in sources:
        if not isinstance(src,str):
            raise ValueError("图片格式错误")
        if src in BUILT_IN:
            im=load_image(ASSETS/src)
        elif plans.frame_path(src):
            im=load_image(plans.frame_path(src))
        else:
            im=load_image(io.BytesIO(base64.b64decode(src.split(",",1)[-1],validate=True)))
        pixels+=im.width*im.height
        if pixels>48_000_000:
            raise ValueError("请缩小素材，总量不能超过 4800 万像素")
        images.append(im)
    return s,images


def respond(data,export):
    s,images=read_job(data)
    if not export:
        layers=encode(s,images,True)
        return json.dumps(dict(layers={k:png(v) for k,v in layers.items()},
                               plot=expression(s["formula"])[::32].tolist(),settings=s)).encode()
    paper=data.get("paper")
    if paper not in (None,"A4","2L"):
        raise ValueError("纸张只支持 A4 和 2L")
    if paper=="2L" and (s["width"]>160 or s["height"]>105):
        raise ValueError("2L 相纸放不下，宽最多 160 mm，高最多 105 mm")
    with TemporaryDirectory() as folder:
        out=Path(folder)
        if paper:
            file=out/"print.pdf"
            print_file(file,s,encode(s,images),images,paper=="2L")
            return file.read_bytes()
        bundle(out,s,images)
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_STORED) as z:
            for p in out.iterdir():
                z.write(p,p.name)
        return buf.getvalue()


KG = ASSETS.parents[1]/"output/kg"      # print files written by idea-cards/kg.py


class StudioHandler(BaseHTTPRequestHandler):
    lock=threading.Lock()
    analysis_lock=threading.Lock()
    looked=0                       # when a visible page last asked for plans
    screen=None                    # what that page shows, for an AI to read

    def send(self,body,kind,status=200):
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        file,_,query=self.path.partition("?")
        file=file.lstrip("/") or "index.html"
        if file.startswith("plans") or file=="on-screen.json":
            return self.send_plans(file,query)
        if file=="kg.json" or file.startswith("kg/"):
            return self.send_kg(file)
        if file not in {p.relative_to(ASSETS).as_posix() for p in ASSETS.rglob("*") if p.is_file()}:
            return self.send_error(404)
        import mimetypes
        self.send((ASSETS/file).read_bytes(),mimetypes.guess_type(file)[0] or "application/octet-stream")

    def send_kg(self,file):
        if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}":
            return self.send_error(403)
        if file=="kg.json":
            report=KG/"report.json"
            return self.send(report.read_bytes() if report.is_file() else b"{}","application/json")
        if re.fullmatch(r"kg/(raster|static|calibration)/KG-[\w-]+\.jpg",file) and (KG/file[3:]).is_file():
            return self.send((KG/file[3:]).read_bytes(),"image/jpeg")
        self.send_error(404)

    def send_plans(self,file,query):
        if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}":
            return self.send_error(403)
        if file=="plans.json":
            if query=="page":
                StudioHandler.looked=time.time()
            body=dict(plans=plans.every(),shown=plans.shown(),watching=time.time()-StudioHandler.looked<5,
                      screen=StudioHandler.screen is not None)
        elif file=="on-screen.json":
            body=StudioHandler.screen
            if body:
                body=dict(body,open=time.time()-StudioHandler.looked<5)
        elif plans.frame_path(file):
            return self.send(plans.frame_path(file).read_bytes(),"image/png")
        else:
            return self.send_error(404)
        self.send(json.dumps(body,ensure_ascii=False).encode(),"application/json")

    def do_POST(self):
        host=f"127.0.0.1:{self.server.server_port}"
        if (self.headers.get("Host")!=host or self.headers.get("Origin")!="http://"+host
                or self.headers.get_content_type()!="application/json" or self.path not in ("/render","/export","/quality","/on-screen","/remove-plan")):
            return self.send_error(403)
        kind="application/json"
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0<length<=48*1024*1024:
                raise ValueError("请将素材缩小至 35 MB 以内")
            if self.path in ("/on-screen","/remove-plan"):
                req=json.loads(self.rfile.read(length))
                if self.path=="/remove-plan":
                    plans.remove(req["id"])
                elif isinstance(req,dict) and length<20000:
                    StudioHandler.screen=req
                return self.send(b"{}",kind)
            with (self.analysis_lock if self.path=="/quality" else self.lock):
                req=json.loads(self.rfile.read(length))
                if self.path=="/quality":
                    from .advisor import compare
                    data=json.dumps(compare(*read_job(req)),allow_nan=False).encode()
                else:
                    data=respond(req,self.path=="/export")
                    if self.path=="/export":
                        kind="application/pdf" if req.get("paper") else "application/zip"
        except (ValueError,TypeError,KeyError,OSError,OverflowError,Image.DecompressionBombError) as e:
            return self.send(str(e).encode(),"text/plain; charset=utf-8",400)
        self.send(data,kind)


class StudioServer(ThreadingHTTPServer):
    request_queue_size=64          # the card shelf opens many connections at once


def serve(port):
    with StudioServer(("127.0.0.1",port),StudioHandler) as http:
        print(f"Paper Motion Studio  http://127.0.0.1:{http.server_port}/",flush=True)
        http.serve_forever()
