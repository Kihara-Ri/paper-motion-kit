"""An AI client, over real pipes, sending plans to a real studio."""
import base64
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import pymupdf
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
RECT = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 145 105"><rect width="145" height="105" fill="#FFC43D"/><circle cx="{}" cy="52" r="20" fill="#0E1833"/></svg>'


class PlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]
        cls.env = {**os.environ, "PAPER_MOTION_PLANS": cls.folder.name, "PAPER_MOTION_PORT": str(cls.port), "PAPER_MOTION_NO_BROWSER": "1"}
        cls.studio = subprocess.Popen([sys.executable, "-m", "papermotion", "studio", "--port", str(cls.port)], cwd=BASE, env=cls.env,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        cls.studio.stdout.readline()
        cls.client = subprocess.Popen([sys.executable, "-m", "papermotion", "mcp"], cwd=BASE, env=cls.env,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.client.stdin.close(); cls.client.wait(10); cls.client.stdout.close()
        cls.studio.terminate(); cls.studio.wait(10); cls.studio.stdout.close()
        cls.folder.cleanup()

    def send(self, method, **params):
        self.client.stdin.write(json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params))+"\n")
        self.client.stdin.flush()
        return json.loads(self.client.stdout.readline())["result"]

    def use(self, tool_name, **args):
        result = self.send("tools/call", name=tool_name, arguments=args)
        text = result["content"][0]["text"]
        return (False, text) if result["isError"] else (True, json.loads(text), result["content"][1:])

    def get(self, path, body=None, **headers):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/{path}", None if body is None else json.dumps(body).encode(),
                                     {"Origin": f"http://127.0.0.1:{self.port}", "Content-Type": "application/json", **headers})
        with urllib.request.urlopen(req) as res:
            return res.read()

    def test_handshake(self):
        hello = self.send("initialize", protocolVersion="2025-06-18")
        self.assertEqual((hello["protocolVersion"], hello["serverInfo"]["name"]), ("2025-06-18", "paper-motion"))
        self.assertEqual([t["name"] for t in self.send("tools/list")["tools"]], ["guide", "show_plan", "plans", "on_screen"])
        self.assertIn("13 山手线", self.use("guide")[1]["现有的卡"])

    def test_card_plan_reaches_the_page(self):
        ok, out, pictures = self.use("show_plan", title="波浪山手线", note="往右拉", cards=["13"], view="full",
                                     settings=dict(mode="slide", formula="3*sin(4*pi*x)", pitch=3, opening=.7))
        self.assertTrue(ok)
        self.assertEqual((out["settings"]["formula"], len(out["check"]), out["studio"]), ("3*sin(4*pi*x)", 3, "已在运行"))
        Image.open(io.BytesIO(base64.b64decode(pictures[0]["data"]))).verify()
        state = json.loads(self.get("plans.json"))
        self.assertEqual((state["shown"]["id"], state["plans"][0]["note"]), (out["id"], "往右拉"))
        frames = [f"plans/{out['id']}/{i}.png?v=1" for i in range(3)]
        self.assertTrue(self.get(frames[2]).startswith(b"\x89PNG"))
        self.assertIn("mask1", json.loads(self.get("render", dict(settings=out["settings"], frames=frames)))["layers"])
        pdf = self.get("export", dict(settings=out["settings"], frames=frames, paper="A4"))
        self.assertEqual(len(pymupdf.open(stream=pdf, filetype="pdf")), 2)
        folder = Path(self.use("plans", id=out["id"])[1]["folder"])          # the saved plan also builds without the page
        with tempfile.TemporaryDirectory() as target:
            subprocess.run([sys.executable, "-m", "papermotion", "build", folder/"plan.json", "--out", target], cwd=BASE, check=True, capture_output=True)
            self.assertTrue((Path(target)/"studio-A4.pdf").is_file())

    @unittest.skipUnless(shutil.which("sips"), "SVG needs macOS")
    def test_drawn_frames_and_replacing(self):
        ok, out, _ = self.use("show_plan", title="圆点", svg=[RECT.format(x) for x in (40, 70, 100)])
        self.assertTrue(ok, out)
        im = Image.open(io.BytesIO(self.get(f"plans/{out['id']}/0.png"))).convert("RGB")
        self.assertEqual((im.size, im.getpixel((480, 624)), im.getpixel((1500, 60))), ((1740, 1260), (14, 24, 51), (255, 196, 61)))
        ok, again, _ = self.use("show_plan", title="圆点二", svg=[RECT.format(x) for x in (100, 70, 40)], replace=out["id"])
        listed = [p for p in self.use("plans")[1]["plans"] if p["id"] == out["id"]]
        self.assertEqual((again["id"], [p["title"] for p in listed]), (out["id"], ["圆点二"]))
        self.assertEqual(len(list(Path(self.folder.name, ".removed").glob(out["id"]+"*"))), 1)
        self.get("remove-plan", dict(id=out["id"]))
        self.assertEqual(self.use("plans", id=out["id"]), (False, "没有这套方案"))

    def test_two_groups_and_files(self):
        ok, out, _ = self.use("show_plan", title="两组", cards=["13", "15"], settings=dict(mode="rotate-view", count=4))
        self.assertEqual((ok, len(out["check"])), (True, 8))
        files = [str(BASE/f"papermotion/studio/train{i}.png") for i in range(4-1)]
        ok, out, _ = self.use("show_plan", title="文件", frames=files, settings=dict(mode="slide"))
        self.assertEqual(out["settings"]["count"], 3)

    def test_refusals_store_nothing(self):
        before = self.use("plans")
        bad = [dict(cards=["13"]), dict(title="a"), dict(title="a", cards=["99"]), dict(title="a", cards=["13"], svg=["<svg/>"]),
               dict(title="a", cards=["13"], settings=dict(pitch=3)), dict(title="a", cards=["13"], settings=dict(mode="slide", slit=1)),
               dict(title="a", cards=["13"], settings=dict(mode="slide", opening=2)), dict(title="a", cards=["13"], settings=dict(mode="spin")),
               dict(title="a", cards=["13"], settings=dict(mode=["slide"])), dict(title="a", cards=["13"], settings=dict(mode="nested")),
               dict(title="a", frames=["train0.png"]*3), dict(title="a", frames=["/etc/hosts"]*3), dict(title="a", frames=["/nowhere.svg"]*3),
               dict(title="a", svg=[RECT.format(1)]*2), dict(title="a", cards=["13"], view="half", settings=dict(mode="rotate")),
               dict(title="a", cards=["13"], replace="../../x"), dict(title="a", cards=[13]), dict(title="x"*25, cards=["13"]),
               dict(title="a", svg=['<svg viewBox="0 0 9 9"><image href="file:///etc/hosts"/></svg>']*3),
               dict(title="a", svg=['<svg viewBox="0 0 9 9"><rect fill="url(http://example.com/a)"/></svg>']*3)]
        for args in bad:
            self.assertFalse(self.use("show_plan", **args)[0], args)
        self.assertEqual(self.use("plans"), before)

    def test_page_to_ai(self):
        self.assertFalse(self.use("on_screen")[1]["open"])
        self.get("plans.json?page")
        self.get("on-screen", dict(title="山手线", settings=dict(mode="slide", pitch=4)))
        now = self.use("on_screen")[1]
        self.assertEqual((now["open"], now["settings"]["pitch"]), (True, 4))

    def test_other_sites_are_refused(self):
        for path, body, headers in (("plans.json", None, dict(Host="evil.example")), ("on-screen.json", None, dict(Host="evil.example")),
                                    ("remove-plan", dict(id="x"), dict(Origin="http://evil.example")), ("plans/../plans.json", None, {}),
                                    ("plans/20260101-000000-abcd/0.png", None, {}), ("plans/shown.json", None, {})):
            with self.assertRaises(urllib.error.HTTPError) as refused:
                self.get(path, body, **headers)
            self.assertIn(refused.exception.code, (403, 404))
            refused.exception.close()

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            job = Path(folder)/"job.json"
            job.write_text(json.dumps(dict(title="命令行", cards=["16"], settings=dict(mode="slide", pitch=4))))
            out = subprocess.run([sys.executable, "-m", "papermotion", "show", job], cwd=BASE, env=self.env, capture_output=True, text=True, check=True)
            self.assertIn("/?plan=", json.loads(out.stdout)["url"])


if __name__ == "__main__":
    unittest.main()
