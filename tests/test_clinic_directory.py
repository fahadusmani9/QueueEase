import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from clinic_directory import CATEGORIES, clinic_snapshot, find_towns, nearest_clinics, valid_position

APP = Path(__file__).resolve().parents[1] / "app.py"


class ClinicDirectoryTests(TestCase):
    def test_real_snapshot_covers_several_towns_and_phone_is_optional(self):
        date, rows = clinic_snapshot()
        self.assertRegex(date, r"^\d{4}-\d{2}-\d{2}$")
        self.assertGreater(len(rows), 1000)
        self.assertTrue(any(r[5] for r in rows))
        self.assertTrue(any(not r[5] for r in rows))
        self.assertEqual(find_towns("ایبٹ آباد")[0][1], "Abbottabad")
        for name in ("Lahore", "Karachi", "Sargodha", "Abbottabad", "Islamabad"):
            with self.subTest(name=name):
                place = find_towns(name)[0]
                nearby = nearest_clinics(place[3:5], 15, CATEGORIES)
                self.assertTrue(nearby)
                self.assertTrue(all(r[0] <= 15 for r in nearby))
                self.assertEqual([r[0] for r in nearby], sorted(r[0] for r in nearby))

    def test_coordinates_and_distance_limits(self):
        self.assertEqual(valid_position(34.15123, 73.21123), (34.15, 73.21))
        for point in ((None, None), (0, 0), ("nan", "72.4")):
            self.assertIsNone(valid_position(*point))
        fake = [
            ["node/1", "Example clinic", 34.151, 73.211, "clinic", ""],
            ["node/2", "Example clinic", 34.1511, 73.2111, "clinic", ""],
            ["way/3", "Example hospital", 34.17, 73.211, "hospital", ""],
            ["node/4", "Distant clinic", 34.7, 73.21, "clinic", ""],
        ]
        self.assertEqual([r[1] for r in nearest_clinics((34.15, 73.21), 10, {"clinic"}, records=fake)],
                         ["node/1"])

    def test_city_and_mock_gps_keep_public_listings_separate_from_demo(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "QUEUEEASE_DATABASE_URL": f"sqlite:///{tmp}/clinic-directory.sqlite3"}):
            with patch("clinic_view.get_gps", return_value={"lat": 34.15, "lon": 73.21}):
                ui = AppTest.from_file(str(APP)).run()
                ui.button(key="qe_jump_clinics").click().run()
                self.assertFalse(ui.exception)
                next(w for w in ui.text_input if w.label == "City or town in Pakistan").set_value("Abbottabad")
                next(b for b in ui.button if b.label == "Find matching towns").click().run()
                self.assertFalse(ui.exception, [getattr(x, "message", "") for x in ui.exception])
                self.assertTrue(any(w.label == "Choose a matching town" for w in ui.selectbox))
                self.assertTrue(any("Not connected to QueueEase" in w.value for w in ui.caption))
                self.assertTrue(any("This clinic and its doctors are fictional" in w.value for w in ui.caption))
                self.assertTrue(any(w.label == "Sample current token" for w in ui.metric))
                ui.radio(key="qe_clinic_origin_mode").set_value("gps").run()
                self.assertFalse(ui.exception)
                self.assertTrue(any("Not connected to QueueEase" in w.value for w in ui.caption))
