import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd

from scraper.scraper import scraper_all_hall


class ManualRescrapeTest(unittest.TestCase):
    def test_force_rescrape_bypasses_existing_rows_and_passes_dates(self):
        self.run_scraper(force="true", expected_scrape=True)

    def test_target_dates_alone_preserves_existing_skip(self):
        self.run_scraper(force="false", expected_scrape=False)

    def run_scraper(self, force, expected_scrape):
        hall = SimpleNamespace(name="テスト店舗", prefecture="東京都", slug="test", period=2)
        client = MagicMock()

        def extract(page, hall_url, period, *, date_filter, target_dates):
            self.assertEqual(target_dates, {"2026-10-08", "2026-10-09"})
            self.assertEqual(date_filter("東京都", hall.name, "2026-10-08"), expected_scrape)
            return []

        with patch.dict(os.environ, {
            "TARGET_DATES": "2026-10-08,2026-10-09", "FORCE_RESCRAPE": force,
        }, clear=True), \
             patch("scraper.scraper._load_hall_list", return_value=[hall]), \
             patch("scraper.scraper.data_to_supabase.get_supabase_client", return_value=client), \
             patch("scraper.scraper.sync_playwright"), \
             patch("scraper.scraper.extract_result_data_by_dates", side_effect=extract), \
             patch("scraper.scraper.has_enough_results", return_value=(True, 10, 1)) as lookup, \
             patch.object(pd.DataFrame, "to_csv"):
            scraper_all_hall()
        if expected_scrape:
            lookup.assert_not_called()
        else:
            lookup.assert_called_once()
        client.table.assert_not_called()
