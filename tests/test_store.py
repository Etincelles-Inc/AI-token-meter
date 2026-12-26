"""Store identity and ownership boundaries must survive packaging."""
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from token_speedometer import __version__, config, install
from token_speedometer.state import EventStore
from tools.build_store import manifest, TEST_IDENTITY, NS

class StoreTests(unittest.TestCase):
    def test_default_store_version_tracks_the_application(self):
        from tools.build_store import STORE_VERSION
        self.assertEqual(STORE_VERSION, __version__ + ".0")

    def test_manual_store_waiting_message_does_not_request_a_proxy(self):
        store = EventStore()
        with patch("token_speedometer.package_identity.is_store_install", return_value=True):
            waiting = store.sample("", "http://127.0.0.1:11434")
            self.assertIn("Connection details", waiting["message"])
            self.assertNotIn("proxy", waiting["message"])
        with patch("token_speedometer.package_identity.is_store_install", return_value=False):
            self.assertIn("capture proxy", store.sample()["message"])

    def test_disabled_native_metrics_use_edition_specific_guidance(self):
        from token_speedometer.automatic import AutoMonitor
        from token_speedometer.adapters import LlamaCppMetricsAdapter
        monitor = AutoMonitor(EventStore())
        self.addCleanup(monitor.close)
        monitor._merge([{"backend": "llamacpp", "upstream": "http://127.0.0.1:8080", "_metrics_disabled": True}])
        record = next(iter(monitor.connections.values()))
        with patch("token_speedometer.automatic.fetch", return_value="{}"):
            for packaged in (True, False):
                with self.subTest(packaged=packaged), patch("token_speedometer.package_identity.is_store_install", return_value=packaged):
                    monitor._sample_record(record, 10)
                    self.assertEqual("shortcuts" in record["value"]["message"], not packaged)
                    self.assertEqual("--metrics" in record["value"]["message"], packaged)
                    with self.assertRaisesRegex(ValueError, "--metrics") as caught:
                        LlamaCppMetricsAdapter().sample("", {}, 10)
                    self.assertEqual("proxy" in str(caught.exception), not packaged)

    def test_store_connection_details_only_offer_native_feeds(self):
        from tempfile import TemporaryDirectory
        from token_speedometer.auto_setup import AutomaticSetup
        from token_speedometer.adapters import probe_connection
        with TemporaryDirectory() as d, patch("token_speedometer.package_identity.is_store_install", return_value=True):
            setup = AutomaticSetup(EventStore(), home=d, folder=d, lifecycle=False)
            try:
                details = setup.report()
                self.assertIn("native metrics", details)
                self.assertNotIn("shortcut", details.lower())
                self.assertNotIn("Continue URL", details)
                engine = {"backend": "ollama", "upstream": "http://127.0.0.1:11434"}
                with patch("token_speedometer.adapters.fetch", return_value="{}"):
                    _, status = probe_connection(engine)
                self.assertIn("Connection details", status["message"])
                self.assertNotIn("capture", status["message"])
            finally:
                setup.close()

    def test_partner_identity_is_exact_and_xml_escaped(self):
        identity={"Name":"Etincelles.TokenMeter","Publisher":"CN=Exact, O=A&B","PublisherDisplayName":"A&B"}
        xml=ET.fromstring(manifest(identity,"0.4.0.0"))
        node=xml.find("{"+NS+"}Identity")
        self.assertEqual(node.attrib["Publisher"],identity["Publisher"])
        self.assertEqual(node.attrib["ProcessorArchitecture"],"x64")
        self.assertIn("runFullTrust",ET.tostring(xml).decode())
    def test_placeholder_and_test_identity_cannot_be_submission(self):
        with self.assertRaises(ValueError):manifest(TEST_IDENTITY,"0.4.0.0")
        with self.assertRaises(ValueError):manifest({**TEST_IDENTITY,"Name":"REPLACE"},"0.4.0.0")
        with self.assertRaises(ValueError):manifest(TEST_IDENTITY,"0.4.0.1",True)
        self.assertIn(b"(Test)",manifest(TEST_IDENTITY,"0.4.0.0",True))
    def test_store_cannot_create_a_second_install_or_self_delete(self):
        with patch("token_speedometer.package_identity.is_store_install",return_value=True):
            with self.assertRaisesRegex(RuntimeError,"Microsoft Store"):install.install()
            with self.assertRaisesRegex(RuntimeError,"Windows Settings"):install.uninstall()
