"""Offline command encoding and snapshot verification."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('soc_client', Path(__file__).resolve().parents[1]/'maintenance_client.py')
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)


class SocClient(unittest.TestCase):
    def test_requests(self):
        for port in ("UART0", "UART1"):
            for address in (0, 1, 21):
                for action, opts, expected in (
                    ("soc-snapshot", {}, "09"), ("soc-policy", {}, "0A"),
                    ("set-soc-policy", dict(mode="oem"), "0B000000"),
                    ("set-soc-policy", dict(mode="monitor", threshold_mv=3550, spread_mv=30), "0B01371E"),
                    ("set-soc-policy", dict(mode="active", threshold_mv=3520, spread_mv=0), "0B023400")):
                    self.assertEqual(client.request(action, address, port, **opts), client.frame(100, expected, address))

    def test_invalid(self):
        for mode, threshold, spread in (("bad",3550,30), ("oem",3550,0), ("monitor",3551,30),
                                        ("active",3500,30), ("active",3600,30), ("active",3550,None),
                                        ("active",3550,True), ("active",3550,101)):
            with self.assertRaises(ValueError):
                client.request("set-soc-policy", mode=mode, threshold_mv=threshold, spread_mv=spread)
        for data in (bytes([1,1,55,0,2]), bytes([1,0,55,0,0]), bytes([1,2,60,0,2]), bytes(4)):
            with self.assertRaises(ValueError):
                client.parse_soc_policy(data)

    def test_replies(self):
        self.assertEqual(client.parse_soc_policy(bytes([1,2,55,30,3]))["effective"], "suspended")
        data = bytearray(32)
        data[0] = 1
        data[8:10] = b'\xff\x9c'
        data[3] = 2
        parsed = client.parse_soc_snapshot(data)
        self.assertEqual(parsed["current_cA"], -100)
        self.assertTrue(parsed["waiting"])
        self.assertFalse(parsed["native_full"])
        for data in (bytes(31), bytes(32), bytes(33)):
            with self.assertRaises(ValueError):
                client.parse_soc_snapshot(data)
