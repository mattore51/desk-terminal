"""Offline checks for widget filters and ticker summaries."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

source = Path(__file__).resolve().parents[1] / 'android/app/src/main/python/desk_android.py'
spec = importlib.util.spec_from_file_location('widget_bridge', source)
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


class AndroidWidget(unittest.TestCase):
    def test_ticker_summary(self):
        self.assertEqual(bridge.tags([], {}), [])
        self.assertEqual(bridge.tags(['NVDA', 'BTC-USD', 'ETH-EUR'], {'NVDA': {'code': 'NV'}}), ['NV', 'BTC', 'ETH'])
        self.assertEqual(bridge.tags(['A', 'B', 'C', 'D', 'E'], {}), ['A', 'B', '+3'])

    def test_widget_filter_and_renamed_symbols(self):
        from types import SimpleNamespace
        common = dict(url='https://example.test/article', source='Example', time='now')
        headlines = [dict(common, title='No ticker', symbols=[]),
                     dict(common, title='With ticker', symbols=['NVDA', 'BTC-USD', 'A', 'B'])]
        for tagged in (True, False):
            with self.subTest(tagged=tagged):
                terminal = SimpleNamespace(
                    ui_settings=lambda: dict(newsTagged=tagged, names={'NVDA': {'code': 'NV'}}),
                    research=SimpleNamespace(TOPICS=[]),
                    news=lambda: {'items': headlines},
                )
                with patch.object(bridge, 'prepare', return_value=terminal):
                    result = json.loads(bridge.widget_news('unused'))
                self.assertEqual(len(result['items']), 1 if tagged else 2)
                self.assertEqual(result['items'][-1]['symbols'], ['NV', 'BTC', '+2'])
                self.assertEqual(len(headlines), 2)
