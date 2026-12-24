import tempfile
import unittest
import dafeiyu_capability_cards as mod


class SkillCardsTest(unittest.TestCase):
    def test_create_load_match_modes(self):
        with tempfile.TemporaryDirectory() as td:
            mod.create_skill(td, "weather", "天气", "提醒", ["天气", "下雨"], "提醒带伞")
            kit = mod.SkillKit(td)
            self.assertEqual(kit.broken, [])
            self.assertEqual([c.id for c in kit.match("今天天气怎么样")], ["weather"])
            self.assertEqual(kit.match("今天天气怎么样", "group"), [])
            self.assertEqual(kit.assemble("会下雨吗"), "提醒带伞")

    def test_invalid_card_reported(self):
        with tempfile.TemporaryDirectory() as td:
            import json
            from pathlib import Path
            bad = Path(td) / "bad"
            bad.mkdir()
            (bad / "skill.json").write_text(json.dumps({"id": "other"}), encoding="utf-8")
            kit = mod.SkillKit(td)
            self.assertEqual(len(kit.broken), 1)
            self.assertEqual(kit.match("天气"), [])


if __name__ == "__main__":
    unittest.main()
