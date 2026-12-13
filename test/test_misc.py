import unittest


class TestMisc(unittest.TestCase):
    def test_safe_component_truncates_long_asset_names(self):
        from dl_coursera.lib.misc import safe_component

        name = 'x' * 300 + '_expiry=1737504000000&hmac=' + 'z' * 40
        short = safe_component(name)
        self.assertLessEqual(len(short), 100)
        self.assertNotEqual(short, name)
        self.assertEqual(safe_component('short.png'), 'short.png')
        self.assertNotEqual(safe_component(name), safe_component(name + 'a'))

    def test_pypi_api(self):
        from dl_coursera.lib.misc import get_latest_app_version

        ver = get_latest_app_version()
        self.assertEqual(len(ver), 3)
