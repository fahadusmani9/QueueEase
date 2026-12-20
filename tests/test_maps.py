import os, tempfile, unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from clinic_directory import find_towns, nearest_clinics
import travel


class HospitalMap(unittest.TestCase):
    def setUp(self):
        self.point = find_towns("Lahore")[0][3:5]
        self.rows = nearest_clinics(self.point, 10, {"hospital"})

    @patch("travel.lookup")
    def test_road(self, lookup):
        lookup.return_value = {"code": "Ok", "durations": [[290, 90, None]]}
        result = travel.compare_times(self.point, self.rows[:3])
        self.assertEqual(list(result.values()), [5, 2])
        dest = self.rows[0][3:5]
        lookup.return_value = {
            "code": "Ok",
            "routes": [
                {
                    "distance": 3000,
                    "duration": 241,
                    "geometry": {"coordinates": [self.point[::-1], dest[::-1]]},
                }
            ],
        }
        km, minutes, line = travel.route(self.point, dest)
        self.assertEqual((km, minutes), (3, 5))
        self.assertEqual(line[-1], tuple(dest))
        self.assertIn("destination=", travel.navigation(dest))
        lookup.return_value = {"code": "NoRoute"}
        with self.assertRaises(ValueError):
            travel.route(self.point, dest)

    @patch("travel.lookup")
    def test_overpass(self, lookup):
        lookup.return_value = {
            "elements": [
                {
                    "type": "way",
                    "id": 123,
                    "tags": {"name": "Demo"},
                    "center": {"lat": 31.56, "lon": 74.35},
                },
                {},
            ]
        }
        self.assertEqual(travel.hospitals(self.point, 40)[0][0], "way/123")
        query = lookup.call_args.kwargs["params"]["data"]
        travel.hospitals(self.point, 10)
        self.assertEqual(query, lookup.call_args.kwargs["params"]["data"])
        self.assertEqual(travel.hospitals((33, 73), 10), [])

    def test_map_page(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ, QUEUEEASE_DATABASE_URL="sqlite:///" + tmp + "/demo.db"
        ):
            app = AppTest.from_file(os.path.abspath("app.py"), default_timeout=15).run()
            app.button(key="qe_jump_clinics").click().run()
            app.text_input[0].input("Lahore")
            next(
                b for b in app.button if b.label == "Find matching towns"
            ).click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.selectbox(key="map_choice").value, self.rows[0][1])
            with patch("travel.compare_times", return_value={self.rows[1][1]: 4}):
                app.button(key="map_compare").click().run()
            self.assertEqual(app.selectbox(key="map_choice").value, self.rows[1][1])
            with patch(
                "travel.route", return_value=(2.5, 4, [self.point, self.rows[1][3:5]])
            ):
                app.button(key="map_route").click().run()
            self.assertTrue(any("2.5 km" in s.value for s in app.success))
            with patch("travel.hospitals", side_effect=ValueError):
                app.button(key="online_hospitals").click().run()
            self.assertTrue(app.warning)
            self.assertFalse(app.exception)
