"""Approval gates with real local files and no external accounts."""

import io
import math
import struct
import json
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from mediafactory import api, captions, core, quality


class DeliveryChecks(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        root = Path(directory)
        self.enterContext(patch.multiple(core, ROOT=root, DB=root / "demo.sqlite3"))
        self.client = self.enterContext(TestClient(api.app))

    def campaign(self, aspect="9:16"):
        result = self.client.post(
            "/campaigns",
            json={
                "name": "Northline",
                "audience": "Workshop",
                "cta": "Try now",
                "color": "293C4A",
                "language": "ru",
                "aspect": aspect,
                "duration": 4,
            },
        )
        self.assertEqual(result.status_code, 200)
        return result.json()["id"]

    def upload_audio(self, *, silent=False):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as target:
            target.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            target.writeframes(
                b"\x00\x00" * 8000
                if silent
                else b"".join(
                    struct.pack("<h", round(2200 * math.sin(math.tau * 240 * i / 8000)))
                    for i in range(8000)
                )
            )
        data = self.client.post(
            "/assets",
            files={"file": ("voice.wav", buf.getvalue())},
            data={"source": "synthetic", "rights": "owner", "approved": "true"},
        )
        self.assertEqual(data.status_code, 200, data.text)
        return core.lookup("asset", data.json()["id"])

    def render(self, preview=True, aspect="9:16", **fields):
        config = {
            "template": "kinetic",
            "lang": "ru",
            "scenes": [{"text": "Новое видео", "seconds": 4}],
            **fields,
        }
        response = self.client.post(
            "/previews" if preview else "/renders/batch",
            json={"campaign": self.campaign(aspect), "configs": [config]},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["jobs"][0]

    def wait(self, job):
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            row = core.lookup("job", job)
            if row["status"] not in ("queued", "rendering"):
                return row
            time.sleep(0.15)
        self.fail("Render stalled")

    def test_asset_drift_fails_closed_and_can_retry(self):
        asset = self.upload_audio()
        source = core.ROOT / ("asset-" + asset["key"])
        data = source.read_bytes()
        source.write_bytes(
            data[:-2] + b"\x01\x02"
        )  # Still a valid WAV; different source bytes.
        job = self.render(audio_id=asset["id"])
        state = self.wait(job)
        self.assertEqual(state["status"], "failed")
        self.assertIn("Исходник изменился", state["error"])
        self.assertFalse(core.folder(job).exists())
        self.assertEqual(
            self.client.get("/artifacts/" + job + "/download").status_code, 409
        )
        source.write_bytes(data)
        self.assertEqual(
            self.client.post("/renders/" + job + "/retry").status_code, 200
        )
        state = self.wait(job)
        self.assertEqual((state["attempt"], state["status"]), (2, "ready"), state)
        folder = core.folder(job)
        self.assertFalse(list(folder.glob("inputs-*")))
        manifest = json.loads((folder / "manifest.json").read_bytes())
        self.assertEqual(manifest["asset_refs"][0]["sha256"], asset["sha256"])

    def test_silent_voice_is_explained_before_encoding(self):
        asset = self.upload_audio(silent=True)
        job = self.render(audio_id=asset["id"])
        state = self.wait(job)
        self.assertEqual(state["status"], "failed")
        self.assertIn("нет звука", state["error"])
        self.assertFalse(core.folder(job).exists())

    def test_staged_bytes_remain_fixed(self):
        asset = self.upload_audio()
        src = core.ROOT / ("asset-" + asset["key"])
        with tempfile.TemporaryDirectory() as tmp:
            copied = quality.snapshot(core.ROOT, Path(tmp), asset, core.MAX_BYTES)
            original = src.read_bytes()
            src.write_bytes(b"edited")
            self.assertEqual(copied.read_bytes(), original)

    def test_changed_version_cannot_use_an_old_approved_link(self):
        job = self.render(preview=False)
        state = self.wait(job)
        base = "/artifacts/" + job

        def approve(seal):
            r = self.client.post(
                base + "/approve", json={"approved": True, "expected_seal": seal}
            )
            self.assertEqual(r.status_code, 200, r.text)

        approve(state["seal"])
        original = base + "/download?expected_seal=" + state["seal"]
        self.assertEqual(self.client.get(original).status_code, 200)
        data = "1\r\n00:00:00,000 --> 00:00:01,000\r\nПривет!\r\n\r\n2\r\n00:00:01,000 --> 00:00:04,000\r\nA & B\r\n"
        save = self.client.post(
            base + "/captions", json={"captions": data, "expected_seal": state["seal"]}
        )
        self.assertEqual(save.status_code, 200, save.text)
        self.assertEqual(self.client.get(original).status_code, 409)
        approve(save.json()["seal"])
        self.assertEqual(self.client.get(original).status_code, 409)
        self.assertEqual(
            self.client.get(
                base + "/download?expected_seal=" + save.json()["seal"]
            ).status_code,
            200,
        )
        vtt = self.client.get(base + "/captions").text
        self.assertIn("A &amp; B", vtt)
        self.assertIn("00:00:01.000 --> 00:00:04.000", vtt)

    def test_caption_validation(self):
        for body in ("  ", "\x01", "\u2028", "A\nB\nC\nD", "a" * 101, "-->"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                captions.tracks("1\n00:00:00,000 --> 00:00:01,000\n" + body, 4)
        one = "1\n00:00:00,000 --> 00:00:02,000\nA"
        for next_block in (
            "2\n00:00:01,500 --> 00:00:04,000\nB",
            "1\n00:00:02,000 --> 00:00:03,000\nB",
            "2\n00:00:02,000 --> 00:00:04,001\nB",
        ):
            with self.subTest(block=next_block), self.assertRaises(ValueError):
                captions.tracks(one + "\n\n" + next_block, 4)

    def test_qc_requires_codecs_rate_audio_and_clean_frames(self):
        spec = dict(
            width=360,
            height=640,
            video_codec="h264",
            audio_codec="aac",
            fps="30/1",
            duration_delta=0.2,
            black_seconds=[],
            max_volume_db=-3.0,
        )
        self.assertTrue(quality.qc_passes(spec, 360, 640))
        for field in (
            {"video_codec": "vp8"},
            {"audio_codec": "opus"},
            {"fps": "25/1"},
            {"fps": "0/0"},
            {"max_volume_db": None},
            {"max_volume_db": 0},
            {"duration_delta": 0.201},
            {"width": 361},
            {"black_seconds": [0.41]},
        ):
            with self.subTest(change=field):
                self.assertFalse(quality.qc_passes(spec | field, 360, 640))

    def test_long_wide_titles_and_registered_png(self):
        for w, h in (
            (1080, 1920),
            (360, 640),
            (1920, 1080),
            (640, 360),
            (1080, 1080),
            (360, 360),
        ):
            for template in core.TEMPLATES:
                layout = quality.title_layout("Ш" * 72, w, h, template, core.FONT)
                face = quality.font_at(core.FONT, layout.font_size)
                self.assertTrue(
                    all(
                        face.getlength(line) <= w * 0.82
                        for line in layout.text.splitlines()
                    )
                )
                self.assertLessEqual(
                    len(layout.text.splitlines())
                    * (sum(face.getmetrics()) + layout.spacing)
                    + layout.travel,
                    h * 0.21,
                )
        with io.BytesIO() as data:
            Image.new("RGB", (128, 96), "#208061").save(data, "PNG")
            uploaded = self.client.post(
                "/assets",
                files={"file": ("sample.png", data.getvalue())},
                data={"source": "synthetic", "rights": "owner", "approved": "true"},
            )
        self.assertEqual(uploaded.status_code, 200, uploaded.text)
        job = self.render(
            aspect="1:1",
            asset_id=uploaded.json()["id"],
            scenes=[{"text": "Ш" * 72, "seconds": 4}],
        )
        state = self.wait(job)
        self.assertEqual(state["status"], "ready", state)
        self.assertEqual((state["qc"]["width"], state["qc"]["height"]), (360, 360))
        self.assertTrue(state["qc"]["passed"])

    def test_bad_csv_is_not_imported_partially(self):
        for blob in (
            b"",
            b"platform,views\n",
            b"platform,views\nfeed,8\nmissing\n",
            b"platform,views\nfeed,2,3\n",
            b"platform,views\nfeed,-1\n",
        ):
            with self.subTest(content=blob):
                resp = self.client.post(
                    "/metrics/import", files={"file": ("bad.csv", blob)}
                )
                self.assertEqual(resp.status_code, 422, resp.text)
        self.assertEqual(self.client.get("/metrics").json()["owned_publications"], [])

    def test_cancelled_job_does_not_leave_partial_files(self):
        # Hold the first encode at a real worker boundary so the cancel isn't a race.
        import threading

        reached, release = threading.Event(), threading.Event()
        real = core.process

        def wait_for_cancel(cmd, job, timeout=90):
            reached.set()
            release.wait(timeout=5)
            if core.lookup("job", job)["status"] == "cancelled":
                raise ValueError("Cancelled")
            real(cmd, job, timeout)

        with patch.object(core, "process", side_effect=wait_for_cancel):
            job = self.render()
            try:
                self.assertTrue(reached.wait(5))
                self.assertEqual(
                    self.client.post("/renders/" + job + "/cancel").status_code, 200
                )
            finally:
                release.set()
            for _ in range(60):
                if not core.folder(job).exists():
                    break
                time.sleep(0.05)
            self.assertFalse(core.folder(job).exists())
        self.assertEqual(core.lookup("job", job)["status"], "cancelled")
        self.assertEqual(
            self.client.post("/renders/" + job + "/retry").status_code, 422
        )
        self.assertEqual(
            self.client.get("/artifacts/" + job + "/download").status_code, 409
        )


if __name__ == "__main__":
    unittest.main()
