import unittest
from unittest.mock import patch

import pandas as pd

from scraper.preprocess_for_db import calc_medal, calc_rb_count, df_data_clean


def result_frame(hall, model="マイジャグラーVI"):
    return pd.DataFrame([{
        "pref": "東京都", "hall": hall, "model": model, "date": "2026-10-08",
        "unit_no": 101, "game": 1000, "bb": 4, "rb": 3, "medal": 100,
    }])


class PreprocessModelConstantsTest(unittest.TestCase):
    def test_unknown_model_stops_before_correction(self):
        for hall, function in [("パーラーディオス下赤塚本店", calc_rb_count),
                               ("ウイングあすと長町店", calc_medal)]:
            with self.subTest(hall=hall):
                frame = result_frame(hall, "定数未登録のテスト機種")
                original = frame.copy(deep=True)
                with self.assertRaisesRegex(ValueError, "補正定数が未定義.*grape_constants.yml.*定数未登録"):
                    function(frame)
                pd.testing.assert_frame_equal(frame, original)

    def test_vi_needs_constants_for_special_halls(self):
        # 未確定のVI定数を追加した時点で、このテストも根拠のある期待値に更新する。
        for hall in ("パーラーディオス下赤塚本店", "ウイングあすと長町店"):
            with self.subTest(hall=hall), patch.object(pd.DataFrame, "to_csv") as save:
                with self.assertRaisesRegex(ValueError, "マイジャグラーVI"):
                    df_data_clean(result_frame(hall))
                save.assert_not_called()

    def test_vi_for_regular_hall_keeps_source_values(self):
        frame = result_frame("テスト店舗")
        with patch.object(pd.DataFrame, "to_csv"):
            cleaned = df_data_clean(frame.copy(deep=True))
        pd.testing.assert_frame_equal(cleaned, frame)

    def test_known_v_still_gets_corrected(self):
        for hall, column in [("パーラーディオス下赤塚本店", "rb"),
                             ("ウイングあすと長町店", "medal")]:
            with self.subTest(hall=hall), patch.object(pd.DataFrame, "to_csv"):
                frame = result_frame(hall, "マイジャグラーV")
                cleaned = df_data_clean(frame.copy(deep=True))
                self.assertEqual(len(cleaned), 1)
                self.assertFalse(cleaned[column].isna().any())
                self.assertNotEqual(cleaned.iloc[0][column], frame.iloc[0][column])
