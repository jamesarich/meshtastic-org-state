import pathlib
import re
import unittest

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"


class Site(unittest.TestCase):
    def test_the_page_never_writes_data_as_markup(self):
        script = (SITE / "app.js").read_text()
        found = re.findall(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function", script)
        self.assertEqual(found, [])

    def test_the_page_loads_no_script_but_its_own(self):
        html = (SITE / "index.html").read_text()
        self.assertEqual(re.findall(r"<script[^>]*>", html), ['<script src="app.js">'])


if __name__ == "__main__":
    unittest.main()
