import unittest

from utils.target_models import (
    build_alias_to_canonical,
    load_target_models,
    match_target_model,
)


class TargetModelsTest(unittest.TestCase):
    def test_canonical_without_aliases_and_disabled_models(self):
        for aliases in (None, [], ["マイジャグラー6"]):
            with self.subTest(aliases=aliases):
                mapping = build_alias_to_canonical([
                    {"canonical_name": "マイジャグラーVI", "aliases": aliases},
                    {"canonical_name": "無効機種", "enabled": False},
                ])
                self.assertEqual(match_target_model("マイジャグラーVI", mapping), "マイジャグラーVI")
                self.assertIsNone(match_target_model("無効機種", mapping))

    def test_vi_variants_without_duplicate_canonical_alias(self):
        mapping = build_alias_to_canonical([
            {"canonical_name": "マイジャグラーVI", "aliases": ["マイジャグラー6"]},
            {"canonical_name": "マイジャグラーV", "aliases": ["マイジャグ5"]},
        ])
        for raw in ("マイジャグラーVI", "マイジャグラーⅥ", "マイジャグラーＶＩ",
                    "マイジャグラー6", "マイジャグラー６", "SマイジャグラーVI", "S マイジャグラー6"):
            with self.subTest(raw=raw):
                self.assertEqual(match_target_model(raw, mapping), "マイジャグラーVI")
        for raw in ("マイジャグラーV", "マイジャグラーⅤ", "マイジャグラーＶ", "SマイジャグラーV", "マイジャグ5"):
            with self.subTest(raw=raw):
                self.assertEqual(match_target_model(raw, mapping), "マイジャグラーV")
        self.assertIsNone(match_target_model("マイジャグラーVII", mapping))

    def test_all_existing_configured_aliases(self):
        items = load_target_models()
        mapping = build_alias_to_canonical(items)
        expected = {"ゴーゴージャグラー3", "マイジャグラーV", "ネオアイムジャグラーEX",
                    "アイムジャグラーEX-TP", "ファンキージャグラー2", "ハッピージャグラーVIII",
                    "ジャグラーガールズ", "ウルトラミラクルジャグラー", "ミスタージャグラー"}
        self.assertTrue(expected.issubset({item["canonical_name"] for item in items}))
        for item in items:
            for raw in [item["canonical_name"], *(item.get("aliases") or [])]:
                with self.subTest(raw=raw):
                    self.assertEqual(match_target_model(raw, mapping), item["canonical_name"])
