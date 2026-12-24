"""Myanmar aliases reuse the existing instant grammar; no input or network."""

import unittest

from freefall import instant


class MyanmarInstantTests(unittest.TestCase):
    def test_scroll_aliases(self):
        for text, expected in [
            ("အောက်ကိုဆွဲပေးပါ", 360),
            ("အောက်ကို   ဆွဲပေးပါ", 360),
            ("အပေါ်ကိုဆွဲပေးပါ", -360),
            ("အပေါ်ကို ဆွဲပေးပါ!", -360),
        ]:
            with self.subTest(text=text):
                self.assertEqual(instant.match(text), instant.Intent("scroll", dy=expected))

    def test_windows_and_macos_key_mapping(self):
        self.assertEqual(instant.match("ချဲ့ပေးပါ", platform="windows").keys, ("control", "="))
        self.assertEqual(instant.match("ချုံ့ပေးပါ", platform="windows").keys, ("control", "-"))
        self.assertEqual(instant.match("ချဲ့ပေးပါ", platform="macos").keys, ("cmd", "="))
        self.assertEqual(instant.match("နောက် TAB", platform="windows").keys, ("control", "tab"))
        self.assertEqual(instant.match("အရင် tab", platform="windows").keys, ("control", "shift", "tab"))

    def test_browser_scope(self):
        cases = {
            "စာမျက်နှာကို ပြန်တင်ပေးပါ": ("control", "r"),
            "နောက်ပြန်သွားပါ": ("alt", "left"),
            "ရှေ့ဆက်သွားပါ": ("alt", "right"),
            "tab အသစ်ဖွင့်ပေးပါ": ("control", "t"),
            "ဒီစာမျက်နှာမှာ ရှာပါ": ("control", "f"),
        }
        for text, keys in cases.items():
            with self.subTest(text=text):
                self.assertEqual(instant.match(text, app="msedge.exe", platform="windows").keys, keys)
                self.assertIsNone(instant.match(text, app="notepad.exe", platform="windows"))
                self.assertIsNone(instant.match(text, platform="windows"))

    def test_quotes_and_compound_tasks_not_translated(self):
        self.assertIsNone(instant.match("အောက်ကိုဆွဲပေးပါ ပြီးရင် click လုပ်"))
        self.assertIsNone(instant.match("အောက်ကိုဆွဲပေးပါ\nချဲ့ပေးပါ"))
        self.assertIsNone(instant.match('"အောက်ကိုဆွဲပေးပါ"'))
        self.assertEqual(
            instant.match('type "အောက်ကိုဆွဲပေးပါ"'),
            instant.Intent("type", text="အောက်ကိုဆွဲပေးပါ"),
        )

    def test_existing_english_aliases(self):
        self.assertEqual(instant.match("scroll down"), instant.Intent("scroll", dy=360))
        self.assertEqual(instant.match("reload", app="chrome.exe", platform="windows").keys, ("control", "r"))
        self.assertIsNone(instant.match("reload", app="notepad.exe", platform="windows"))

    def test_existing_plan_format(self):
        match = instant.match("အောက်ကိုဆွဲပေးပါ", platform="windows")
        self.assertEqual(instant.plan(match, 200, 100), ["scroll 100 50 0 360"])


if __name__ == "__main__":
    unittest.main()
