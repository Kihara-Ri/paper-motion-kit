"""Small local build pipeline. No uploads, model calls or deployment."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from PIL import Image, ImageOps

from . import __version__
from .core import Profile, interlace, normalize_frames, normalize_insert, prepare_front
from .demo import make_front, make_iris_frames
from .export import export_print_kit
from .preview import export_layer_view, export_preview
from .radial import RadialReveal, encode_radial
from .shutter import CameraRegistration, SHUTTER_LABELS, shutter_frames
from .sleeve import ExistingSleeve, reveal_panels


def _read_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object: " + path.name)
    return data


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextmanager
def _publish_lock(outdir: Path):
    """Serialise publication when two build processes share an output folder."""
    with (outdir / ".papermotion.lock").open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield  # Closing the handle releases the OS lock, including on failure.


def _obsolete_parts(outdir: Path, current: dict) -> list[Path]:
    try:
        previous = _read_json(outdir / "manifest.json").get("output_sha256", {})
    except (OSError, ValueError):
        return []
    if not isinstance(previous, dict):
        return []
    parts = []
    for name in previous.keys() - current.keys():
        if not re.fullmatch(r"(grid-check\.pdf|studio-(?:A4|2L)\.pdf|source-0[0-9]\.png|source-1[0-5]\.png|mask[12]\.png|studio\.json|print-proof\.html|paper-shutter-layers\.html|lever-sleeve-layers\.html|stock-card-layers\.html|stock-[a-z]+\.(png|pdf)|print-pack\.zip|workshop-guide\.pdf|(sleeve-pocket|sleeve-face-cut|barrier|front-cut|insert-trim|camera-[a-z-]+)\.svg|(interlaced|front|insert)\.png|frames/frame-[0-9]{2}\.png)", name):
            continue
        path = outdir / name
        if path.is_file() and not path.is_symlink() and not path.parent.is_symlink() and _hash(path) == previous[name]:
            parts.append(path)
    return parts


def _stage_preview_alias(stage: Path, manifest: dict) -> list[Path]:
    """Keep an existing public URL and its relative downloads on the very same build."""
    alias = manifest.get("preview_alias")
    if alias is None:
        return []
    if not isinstance(alias, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", alias):
        raise ValueError("preview_alias must be one directory name")
    folder = stage / alias
    folder.mkdir()
    published = []
    for name in [*manifest["output_sha256"], "index.html", "manifest.json"]:
        source = stage / ("preview.html" if name == "index.html" else name)
        dest = folder / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, dest)
        except OSError:
            shutil.copyfile(source, dest)
        published.append(dest.relative_to(stage))
    return published


def build(project_path: Path, outdir: Path) -> dict:
    # Compile into a private directory so a bad input or a rendering failure
    # cannot overwrite a previously usable set of manufacturing files.
    outdir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".building-", dir=outdir) as folder:
        stage = Path(folder)
        manifest = _compile(project_path, stage)
        aliases = _stage_preview_alias(stage, manifest)
        with _publish_lock(outdir):
            if aliases and (outdir / manifest["preview_alias"]).is_symlink():
                raise ValueError("The preview alias directory must be inside the build")
            obsolete = _obsolete_parts(outdir, manifest["output_sha256"])
            if aliases:
                obsolete.extend(_obsolete_parts(outdir / manifest["preview_alias"], manifest["output_sha256"]))
            for name in [*manifest["output_sha256"], *aliases]:
                dest = outdir / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                (stage / name).replace(dest)
            for path in obsolete:
                path.unlink()
            (stage / "manifest.json").replace(outdir / "manifest.json")
    return manifest


def _compile(project_path: Path, outdir: Path) -> dict:
    project_path = project_path.resolve()
    project = _read_json(project_path)
    if project.get("schema_version") != 1:
        raise ValueError("Only project schema_version 1 is supported")
    if project.get("mechanism") == "studio":
        from .workshop import compile_project
        return compile_project(project, project_path.parent, outdir)
    if project.get("mechanism") == "paper-iris":
        from .camera_export import build_camera
        return build_camera(project_path, project, outdir)
    if "profile" not in project:
        raise ValueError("project.profile is required")
    base = project_path.parent
    profile_path = (base / project["profile"]).resolve()
    profile = Profile.from_dict(_read_json(profile_path))
    insert_only = isinstance(profile.sleeve, ExistingSleeve)
    animation = project.get("animation", {})
    if not isinstance(animation, dict):
        raise ValueError("animation must be an object")
    kind = animation.get("type", "frames")
    inputs = {"project": _hash(project_path), "profile": _hash(profile_path)}
    if kind == "stock-collection":
        from .stock_export import export_collection
        paths, geometry, sources = export_collection(outdir, profile, base / animation["camera"],
                                                     animation.get("layout","sampler"))
        manifest = {
            "schema_version": 1, "compiler": f"paper-motion-kit/{__version__}",
            "project": project["name"], "mechanism": "fixed-barrier-interchangeable-inserts",
            "calibration_status": "UNVERIFIED_PHYSICAL_SAMPLE", "production_parts": ["insert"],
            "profile": profile.to_dict(), "geometry": geometry,
            "input_sha256": {**inputs, **{key: _hash(path) for key, path in sources.items()}},
            "outputs": {key: path.name for key, path in paths.items()},
            "output_sha256": {path.name: _hash(path) for path in paths.values()},
        }
        if geometry["layout"] in ("full-draw", "scanimation"):
            manifest["mechanism"] = ("existing-sleeve-scanimation" if geometry["layout"] == "scanimation"
                                     else "existing-sleeve-continuous-edge-reveal")
            manifest["stroke_mm"] = geometry["travelMm"]
            manifest["profile_role"] = "existing-sleeve-grating-geometry"
        if "preview_alias" in project:
            manifest["preview_alias"] = project["preview_alias"]
        (outdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return manifest
    panels = []
    frames = []
    radial = None
    shutter = None
    labels = animation.get("labels", [])
    if kind == "iris":
        subject = None
        if animation.get("asset"):
            asset_path = (base / animation["asset"]).resolve()
            with Image.open(asset_path) as image:
                subject = ImageOps.exif_transpose(image).convert("RGBA")
            inputs["subject"] = _hash(asset_path)
        frames = make_iris_frames(profile, blades=animation.get("blades", 9), subject=subject)
    elif kind in ("frames", "radial-reveal"):
        names = animation.get("files", [])
        if not isinstance(names, list) or not names:
            raise ValueError("animation.files must contain registered frame image paths")
        paths = [(base / value).resolve() for value in names]
        frames = normalize_frames(paths, profile, project.get("placement_mm"))
        if kind == "radial-reveal":
            radial = RadialReveal.from_spec(profile, animation)
        for index, path in enumerate(paths):
            inputs["frame_" + str(index)] = _hash(path)
    elif kind == "shutter-frames":
        shutter = CameraRegistration.from_spec(profile, animation)
        assets = {}
        for key in ("artwork", "blade_grain"):
            if not isinstance(animation.get(key), str) or not animation[key]:
                raise ValueError(f"shutter-frames requires an {key} image")
            assets[key] = base / animation[key]
            inputs[key] = _hash(assets[key])
        with Image.open(assets["blade_grain"]) as grain:
            frames = shutter_frames(profile, shutter, normalize_insert(assets["artwork"], profile), grain)
        labels = SHUTTER_LABELS
    elif kind == "edge-sequence":
        panels = reveal_panels(profile, animation.get("panels"))
        if not isinstance(animation.get("file"), str) or not animation["file"]:
            raise ValueError("edge-sequence needs one full-size insert artwork file")
        artwork = (base / animation["file"]).resolve()
        mixed = normalize_insert(artwork, profile)
        inputs["insert_art"] = _hash(artwork)
    else:
        raise ValueError("Unknown animation.type: " + str(kind))

    if project.get("mechanism") == "lever-sleeve":
        from .lever_export import export_lever_sleeve
        if not shutter or insert_only:
            raise ValueError("The lever sleeve needs four registered shutter frames and a printable face")
        output_paths, geometry = export_lever_sleeve(outdir,profile,shutter,frames,project["title"])
        proof = outdir / "print-proof.html"
        shutil.copyfile(output_paths["preview"], proof)
        output_paths["print_preview"] = proof
        manifest = {
            "schema_version": 1, "compiler": f"paper-motion-kit/{__version__}",
            "project": project["name"], "mechanism": "lever-sleeve",
            "calibration_status": "UNVERIFIED_PHYSICAL_SAMPLE", "input_sha256": inputs,
            "profile_role": "optical-grid-registration", "profile": profile.to_dict(), "geometry": geometry,
            "outputs": {key:path.name for key,path in output_paths.items()},
            "output_sha256": {path.name:_hash(path) for path in output_paths.values()},
        }
        if "preview_alias" in project:
            manifest["preview_alias"] = project["preview_alias"]
        (outdir/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
        return manifest

    if project.get("front"):
        front_path = (base / project["front"]).resolve()
        with Image.open(front_path) as image:
            front = image.convert("RGBA")
        if front.size != profile.canvas_px:
            raise ValueError("front must use the compiled canvas size " + str(profile.canvas_px))
        inputs["front"] = _hash(front_path)
    elif insert_only:
        front = None
    elif profile.sleeve:
        front = Image.new("RGB", profile.canvas_px, profile.sleeve.color)
    else:
        front = make_front(profile)
    if front is not None:
        front = prepare_front(front, profile)

    back = None
    if project.get("back"):
        if profile.sleeve is None:
            raise ValueError("project.back requires a sleeve profile")
        source = (base / project["back"]).resolve()
        with Image.open(source) as image:
            art = ImageOps.exif_transpose(image).convert("RGBA")
        back = ImageOps.pad(art, profile.canvas_px, method=Image.Resampling.LANCZOS,
                            color="white")
        inputs["back"] = _hash(source)

    outdir.mkdir(parents=True, exist_ok=True)
    frame_dir = outdir / "frames"
    # Older camera projects may name a concept animation. The print and its proof
    # now have one source of ink regardless of that retired presentation setting.
    legacy_motion = project.get("preview_motion")
    if legacy_motion is not None and (not radial or not isinstance(legacy_motion, dict)
                                      or legacy_motion.get("type") != "single-opening"):
        raise ValueError("Unknown preview_motion for this print project")
    if radial:
        mixed = encode_radial(frames, profile, radial)
        frames = []  # This design delivers one encoded print with no playable frame sequence.
    if frames:
        mixed = interlace(frames, profile)
        frame_dir.mkdir(exist_ok=True)
    frame_paths = []
    for index, frame in enumerate(frames):
        path = frame_dir / ("frame-" + str(index).zfill(2) + ".png")
        frame.save(path, dpi=(profile.effective_dpi, profile.effective_dpi))
        frame_paths.append(path)
    ink_key = "insert" if panels or radial or shutter else "interlaced"
    mixed_path = outdir / (ink_key + ".png")
    mixed.save(mixed_path, dpi=(profile.effective_dpi, profile.effective_dpi))
    output_paths = export_print_kit(outdir, profile, mixed, front, back=back, panels=panels,
                                    radial=radial, shutter=shutter)
    if front is not None and not insert_only:
        front_path = outdir / "front.png"
        front.save(front_path, dpi=(profile.effective_dpi, profile.effective_dpi))
        output_paths["front"] = front_path
    title = str(project.get("title") or project.get("name") or "抽拉卡")
    preview_options = dict(back=back, frame_labels=labels, focus_mm=project.get("preview_focus_mm"),
                           panels=panels, radial=radial, shutter=shutter)
    preview_path = export_preview(outdir / "preview.html", profile, mixed, front, title=title, **preview_options)
    if radial or shutter:
        # The original proof URL is a bookmark for the same physical preview.
        proof = outdir / "print-proof.html"
        shutil.copyfile(preview_path, proof)
        output_paths["print_preview"] = proof
        output_paths["layer_view"] = export_layer_view(outdir / "paper-shutter-layers.html", profile, mixed,
                                                      shutter or radial, labels=labels if shutter else ())
    if radial:
        source = project.get("workshop_pdf") or (legacy_motion or {}).get("workshop_pdf")
        if source is not None:
            if not isinstance(source, str) or Path(source).suffix.lower() != ".pdf":
                raise ValueError("workshop_pdf must name a PDF file")
            workshop = outdir / "workshop-guide.pdf"
            shutil.copyfile(base / source, workshop)
            output_paths["workshop_guide"] = workshop
            inputs["workshop_guide"] = _hash(workshop)
    output_paths.update({ink_key: mixed_path, "preview": preview_path})
    manifest = {
        "schema_version": 1,
        "compiler": f"paper-motion-kit/{__version__}",
        "project": project.get("name", project_path.stem),
        "calibration_status": "UNVERIFIED_PHYSICAL_SAMPLE",
        "profile": profile.to_dict(),
        "derived": {
            "canvas_px": list(profile.canvas_px),
            "strip_px": profile.strip_px,
            "pixel_mm": profile.pixel_mm,
            "effective_dpi": profile.effective_dpi,
            "period_mm": profile.period_mm,
        },
        "input_sha256": inputs,
        "outputs": {key: str(path.relative_to(outdir)) for key, path in output_paths.items()},
        "output_sha256": {str(path.relative_to(outdir)): _hash(path) for path in list(output_paths.values()) + frame_paths},
        "warnings": [
            "Sample dimensions have not been measured against a purchased sleeve or physically printed.",
            "Cut only along the defined insert contour; image whitespace may be structural.",
            "Print PDF at actual size. Do not fit to page or resize the interlaced PNG.",
            ("Dry-fit the scored pocket and align the slotted face before gluing. The insert is removable."
             if profile.sleeve else "This reference kit requires a separate compatible sleeve."),
            "Independent frames must share one canvas and registration; AI image generation is not called by this MVP.",
            "The front-panel opening is compiled from the rectangular profile window; source alpha does not define the cut shape.",
        ],
    }
    if insert_only:
        manifest["mechanism"] = "sleeve-edge-reveal" if panels else "fixed-barrier-moving-insert"
        if radial:
            manifest["mechanism"] = "fixed-barrier-radial-reveal"
            manifest["stroke_mm"] = radial.stroke
            manifest["lens_mm"] = radial.lens
        manifest["production_parts"] = ["insert"]
        if panels:
            manifest["reveal_panels"] = [{"label": panel.label, "box_mm": panel.box_mm,
                                          "pull_mm": panel.pull_range(profile.sleeve.width_mm)} for panel in panels]
        manifest["warnings"] = [
            "The sleeve is the existing optical mask. Print the moving insert at actual size.",
            "Pitch, slit width and register are estimates from the product photograph. Physical fit is unverified.",
        ]
    if shutter:
        manifest["mechanism"] = "fixed-barrier-four-frame-shutter"
        manifest["lens_mm"] = shutter.lens
        manifest["frame_stops_mm"] = [round(i*profile.slit_width_mm, 10) for i in range(profile.frame_count)]
        manifest["frame_labels"] = list(labels)
        if not insert_only:
            manifest["production_parts"] = ["slotted-face", "guide-pocket", "insert"]
    if "preview_alias" in project:
        manifest["preview_alias"] = project["preview_alias"]
    manifest_path = outdir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


class PreviewHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        if urlsplit(path).path in ("/", "/index.html"):
            path = "/preview.html"
        return super().translate_path(path)


def serve_preview(project: Path, outdir: Path, port: int) -> None:
    if not 0 <= port <= 65535:
        raise ValueError("port must be between 0 and 65535")
    handler = partial(PreviewHandler, directory=str(outdir.resolve()))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        build(project, outdir)
        print(f"Paper Motion Kit  http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile a pull-card animation into an actual-size print kit")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("build", help="Build from a project JSON")
    command.add_argument("project", type=Path)
    command.add_argument("--out", type=Path, default=Path("build/card"))
    inspect = commands.add_parser("profile", help="Inspect physical profile and derived raster density")
    inspect.add_argument("profile", type=Path)
    preview = commands.add_parser("preview", help="Build a card and serve its interactive frontend locally")
    preview.add_argument("project", nargs="?", type=Path, default=Path("examples/camera-shutter/stock-collection.json"))
    preview.add_argument("--out", type=Path)
    preview.add_argument("--port", type=int, default=4173)
    studio = commands.add_parser("studio", help="Open the local optical editor")
    studio.add_argument("--port", type=int, default=4175)
    show = commands.add_parser("show", help="Put a studio project JSON on the studio page")
    show.add_argument("project", type=Path)
    show.add_argument("--title")
    commands.add_parser("mcp", help="Serve AI clients over standard input and output")
    args = parser.parse_args(argv)
    try:
        if args.command == "studio":
            from .workshop import serve
            serve(args.port)
        elif args.command == "mcp":
            from .mcp import run
            run()
        elif args.command == "show":
            from .mcp import call
            project = _read_json(args.project)
            job = {key: project[key] for key in ("note", "settings", "cards", "svg", "view") if key in project}
            if "frames" in project:
                job["frames"] = [str((args.project.resolve().parent / f).resolve()) for f in project["frames"]]
            job["title"] = args.title or project.get("title") or args.project.stem[:24]
            print(json.dumps(call("show_plan", job)[0], ensure_ascii=False, indent=2))
        elif args.command == "profile":
            profile = Profile.from_dict(_read_json(args.profile))
            print(json.dumps({"profile": profile.to_dict(), "canvas_px": profile.canvas_px,
                              "strip_px": profile.strip_px, "effective_dpi": profile.effective_dpi,
                              "period_mm": profile.period_mm}, ensure_ascii=False, indent=2))
        elif args.command == "preview":
            outdir = args.out or Path("build") / args.project.resolve().parent.name
            serve_preview(args.project, outdir, args.port)
        else:
            manifest = build(args.project, args.out)
            print(json.dumps({"project": manifest["project"], "output": str(args.out.resolve()),
                              "calibration_status": manifest["calibration_status"],
                              "outputs": manifest["outputs"]}, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    return 2
