"""Store identity and ownership boundaries must survive packaging."""
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from token_speedometer import config, install
from tools.build_store import manifest, TEST_IDENTITY, NS

class StoreTests(unittest.TestCase):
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
