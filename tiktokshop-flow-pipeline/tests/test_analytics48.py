"""48-hour readiness, grouped recommendations, CSV transactions, sync and A/B exports."""
from datetime import datetime, timedelta
import csv
import io
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))

from analytics48 import (DETAILS, VN, csv_export, csv_import, due, insights, opening, save_test,
                         update_results, validate_numbers, verdict)
from flow_finish import ffmpeg
from flow_plan import policy
from studio_data import Store
from studio_drive import Desktop, sync


class Performance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.store = Store(self.base / "local")
        self.start = datetime(2024, 1, 1, 21, 45, tzinfo=VN)

    def post(self, **opts):
        self.start += timedelta(hours=1)
        values = dict(code="S05", variant="A", mode="photo", status="posted", title="Áo đen",
                      at=self.start.strftime("%Y-%m-%dT%H:%M"))
        return self.store.event({**values, **opts})

    def measure(self, post, views=1000, clicks=70, orders=5, retention=45, revenue=None):
        metric = dict(views=views, clicks=clicks, orders=orders, retention=retention, revenue=revenue)
        update_results(self.store, [{**post, "result48":metric}])
        return self.store.read()[post["id"]]

    def summary(self):
        return self.store.state()["insights"]

    def create_test(self):
        pick = self.summary()["products"]["S05"]["proposal"]
        return save_test(self.store, dict(code="S05",proposal=pick))

    def test_deadline_and_nonposted(self):
        post = self.post(at="2024-02-28T20:47")
        deadline = datetime(2024,3,1,20,47,tzinfo=VN)
        self.assertEqual(due(post), deadline)
        planned = self.post(status="planned")
        rows = self.store.read()
        self.assertEqual(insights(rows,deadline-timedelta(seconds=1))["posts"][post["id"]]["state"], "waiting")
        report = insights(rows,deadline)
        self.assertEqual(report["posts"][post["id"]]["state"],"ready")
        self.assertNotIn(planned["id"],report["posts"])
        for invalid in (planned,self.post(status="draft"),self.post(at="2099-01-01T20:00")):
            with self.assertRaisesRegex(ValueError,"48 giờ"):
                self.measure(invalid)

    def test_weighted_denominators_and_missing_sales(self):
        self.measure(self.post(), views=100,clicks=10,orders=1,retention=80)
        self.measure(self.post(), views=900,clicks=30,orders=1,retention=30,revenue=123000)
        totals = self.summary()["totals"]
        self.assertEqual((totals["ctr"],totals["cvr"],totals["retention"]),(4,5,35))
        self.assertEqual((totals["revenue"],totals["reported"]),(123000,1))
        self.measure(self.post(code="S01"),0,0,0,0)
        empty = self.summary()["products"]["S01"]["stats"]
        self.assertTrue(all(empty[k] is None for k in ["cvr","retention","ctr","revenue"]))

    def test_invalid_counts_rejected(self):
        base = dict(views=200,clicks=20,orders=4,retention=56.8,revenue=419000)
        for edit in [dict(views=-1),dict(clicks=True),dict(clicks=201),dict(orders=21),
                     dict(orders=0),dict(retention=float("nan")),dict(retention=101),dict(revenue=-1)]:
            with self.assertRaises(ValueError):
                validate_numbers({**base,**edit})

    def test_edits_are_versioned_and_do_not_double_count(self):
        original = self.post()
        recorded = self.measure(original)
        with self.assertRaisesRegex(ValueError,"thay đổi"):
            self.measure(original)
        with self.assertRaisesRegex(ValueError,"Xóa số liệu"):
            self.store.event(dict(recorded,code="S01"))
        changed = self.store.event(dict(recorded,title="Chỉnh tiêu đề"))
        corrected = self.measure(changed,orders=10)
        self.assertEqual(self.summary()["totals"]["orders"],10)
        self.assertEqual(self.summary()["totals"]["count"],1)
        update_results(self.store,[dict(corrected,result48=None)])
        self.assertEqual(self.summary()["totals"]["count"],0)
        self.assertEqual(self.summary()["posts"][original["id"]]["state"],"ready")

    def test_clock_rollback_still_advances_revision(self):
        first = self.post()
        first["modified"] = "2099-01-01T00:00:00.000000+00:00"
        self.store.write({first["id"]: first})
        measured = self.measure(first)
        self.assertGreater(measured["modified"], first["modified"])
        changed = self.store.event(dict(measured, title="Bản mới"))
        self.assertGreater(changed["modified"], measured["modified"])
        with self.assertRaisesRegex(ValueError,"thay đổi"):
            self.measure(measured)

    def test_duplicate_post_and_deletion(self):
        first = self.measure(self.post(link="https://www.tiktok.com/@shop/video/123?source=test"))
        duplicate = self.post(link="https://m.tiktok.com/@shop/video/123/")
        with self.assertRaisesRegex(ValueError,"đã có kết quả"):
            self.measure(duplicate)
        self.store.event(dict(first,deleted=True))
        self.measure(duplicate)
        self.assertEqual(self.summary()["totals"]["count"],1)

    def test_conversion_click_and_small_samples_are_distinct(self):
        source = self.measure(self.post(),views=2000,clicks=110,orders=15)
        self.measure(self.post(variant="B"),views=1000,clicks=300,orders=4)
        self.measure(self.post(variant="C"),views=3,clicks=1,orders=1)
        self.measure(self.post(code="S09"),views=1000,clicks=19,orders=18)
        report = self.summary()["products"]
        self.assertIsNone(report["S09"]["proposal"])
        self.assertEqual(report["S05"]["proposal"]["source"],source["id"])
        self.assertEqual(report["S05"]["clicks"]["variant"],"B")
        self.assertEqual(report["S05"]["leader"]["variant"],"A")
        self.assertIn("ánh kim", report["S05"]["proposal"]["hooks"]["A"])

    def test_all_supported_scripts_are_specific_and_policy_checked(self):
        for sku in DETAILS:
            for letter in "ABCDE":
                for i in range(6):
                    pair = opening(sku,letter,i)
                    self.assertNotEqual(*pair)
                    self.assertFalse(policy(list(zip("AB",pair))))
                    self.assertFalse(any("da thật" in hook for hook in pair))

    def test_csv_template_preview_quoted_fields_and_atomicity(self):
        first = self.post(title='=TEST("A, B")')
        self.post()
        self.post(status="planned")
        template = csv_export(self.store.read(),template=True).decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(template)))
        self.assertEqual(len(rows),3)
        self.assertTrue(rows[1][5].startswith("'="))
        rows[1][-5:] = ["1000","58,5","60","2","100000"]
        rows[2][-5:] = ["100","50","2000","5",""]
        def file():
            buf = io.StringIO()
            csv.writer(buf).writerows(rows)
            return buf.getvalue()
        with self.assertRaises(ValueError):
            csv_import(self.store,file(),False)
        self.assertNotIn("result48",self.store.read()[first["id"]])
        rows[2][-3] = "12"
        self.assertEqual(len(csv_import(self.store,file(),True)["updates"]),2)
        self.assertEqual(self.summary()["totals"]["count"],0)
        csv_import(self.store,file(),False)
        self.assertEqual(self.summary()["totals"]["orders"],7)
        self.assertIn(b"58.5",csv_export(self.store.read()))
        with self.assertRaises(ValueError):
            csv_import(self.store,file(),False)

    def test_ab_feedback_and_no_duplicate_arm(self):
        self.measure(self.post())
        ab = self.create_test()
        self.assertEqual(self.summary()["tests"][ab["id"]]["verdict"],"waiting")
        self.measure(self.post(experiment=ab["id"],arm="A"),clicks=40,orders=2)
        with self.assertRaisesRegex(ValueError,"đã lên lịch"):
            self.post(experiment=ab["id"],arm="A")
        self.measure(self.post(experiment=ab["id"],arm="B"),clicks=80,orders=13)
        info = self.summary()
        self.assertEqual(info["tests"][ab["id"]]["verdict"],"B")
        proposal = info["products"]["S05"]["proposal"]
        self.assertEqual(proposal["hooks"]["A"],ab["hooks"]["B"])
        self.assertEqual(proposal["learned"],ab["id"])
        self.assertNotIn(proposal["hooks"]["B"],ab["hooks"].values())
        self.assertNotEqual(proposal["hooks"]["A"],proposal["hooks"]["B"])

    def test_ties_and_insufficient_data(self):
        a = self.measure(self.post(),clicks=60,orders=6)
        b = self.measure(self.post(),clicks=50,orders=5)
        c = self.measure(self.post(),clicks=19,orders=10)
        self.assertEqual(verdict([a,b]),"tie")
        self.assertEqual(verdict([a,c]),"small")

    def test_drive_round_trip(self):
        self.measure(self.post())
        self.create_test()
        other = Store(self.base/"other")
        drive = Desktop(self.base)
        for store in self.store,other:
            revision = sync(store,drive,False)["revision"]
            sync(store,drive,False,preview=False,revision=revision)
        self.assertEqual(other.read(),self.store.read())
        self.assertEqual(other.state()["insights"]["products"],self.summary()["products"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_ab_only_changes_first_ninety_frames(self):
        file = self.base / "input.mp4"
        ffmpeg("-f","lavfi","-i","testsrc2=s=360x640:r=24:d=15","-f","lavfi","-i","sine=frequency=450",
               "-t","15","-c:v","libx264","-c:a","aac",file)
        video = self.store.add_video(file, "S05","Thử")
        self.measure(self.post(video=video["id"]))
        ab = self.create_test()
        result = self.store.render_test(ab)
        videos, sounds = [], []
        for side in ("A","B"):
            clip = self.store.media / (result["outputs"][side]+".mp4")
            data = ffmpeg("-i",clip,"-map","0:v","-f","framemd5","pipe:1")
            videos.append([r for r in data.splitlines() if not r.startswith(b"#")])
            sounds.append(ffmpeg("-i",clip,"-map","0:a","-c","copy","-f","hash","pipe:1"))
        self.assertEqual([len(v) for v in videos],[450,450])
        self.assertTrue(all(a!=b for a,b in zip(videos[0][:90],videos[1][:90])))
        self.assertEqual(videos[0][90:],videos[1][90:])
        self.assertEqual(sounds[0],sounds[1])
        with self.assertRaises(ValueError):
            self.store.render_test(ab)
