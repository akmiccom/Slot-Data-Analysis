import unittest
from unittest.mock import MagicMock, patch

from scraper.scraping_date_page import extract_model_url
from scraper.scraping_model_page import extract_model_data
from utils.target_models import build_alias_to_canonical


def collection(items):
    result = MagicMock()
    result.count.return_value = len(items)
    result.nth.side_effect = items.__getitem__
    return result


def text_element(text):
    element = MagicMock()
    element.inner_text.return_value = text
    return element


class ModelPageMatchingTest(unittest.TestCase):
    def scrape(self, date_name, model_name):
        mapping = build_alias_to_canonical([
            {"canonical_name": "マイジャグラーVI", "aliases": ["マイジャグラー6"]},
            {"canonical_name": "マイジャグラーV", "aliases": []},
        ])
        date_page = MagicMock()
        link = text_element(date_name)
        link.get_attribute.return_value = "?kishu=1"
        date_page.locator.return_value.nth.return_value.locator.return_value = collection([link])
        with patch("scraper.scraping_date_page.build_alias_to_canonical", return_value=mapping):
            urls = extract_model_url(date_page, "テスト店舗", "東京都", "https://example.test/day/", "2026-10-08")
        self.assertEqual(len(urls), 1)
        self.assertEqual(urls[0][5], "マイジャグラーVI")

        header = MagicMock()
        header.locator.side_effect = lambda css: collection(
            [text_element(x) for x in ["台番", "G数", "BB", "RB", "差枚"]] if css == "th" else []
        )
        row = MagicMock()
        row.locator.return_value = collection([text_element(x) for x in ["101", "1000", "4", "3", "100"]])
        model_page = MagicMock()
        model_page.locator.side_effect = lambda css: (
            collection([text_element(model_name + " グラフ一覧")])
            if css == "div.tab_content > h2" else collection([header, row])
        )
        with patch("scraper.scraping_model_page.build_alias_to_canonical", return_value=mapping), \
             patch("scraper.scraping_model_page.wait_random_delay"):
            return extract_model_data(model_page, urls)

    def test_different_vi_names_on_date_and_model_pages(self):
        for date_name, model_name in [("マイジャグラー6", "マイジャグラーVI"),
                                      ("マイジャグラーVI", "マイジャグラー6")]:
            with self.subTest(date_name=date_name, model_name=model_name):
                result = self.scrape(date_name, model_name)
                self.assertEqual(len(result), 1)
                self.assertEqual(result.iloc[0]["model"], "マイジャグラーVI")
                self.assertEqual(result.iloc[0]["台番"], "101")

    def test_v_heading_is_not_accepted_as_vi(self):
        self.assertTrue(self.scrape("マイジャグラー6", "マイジャグラーV").empty)
