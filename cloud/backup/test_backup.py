import io
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from cryptography.exceptions import InvalidTag
from backup import AESGCM, PREFIX, cycle, download


class TestBackups(unittest.TestCase):
    def setUp(self):
        self.s3 = MagicMock()
        self.cipher = AESGCM.generate_key(bit_length=256)
        self.args = self.s3, "bucket", AESGCM(self.cipher)
        self.s3.get_object.side_effect = lambda **kw: {
            "Body": io.BytesIO(self.s3.put_object.call_args.kwargs["Body"])}
        self.pages = self.s3.get_paginator.return_value.paginate

    @patch("backup.subprocess.check_output", return_value=b"PGDMPtest")
    def test_round_trip_and_retention(self, dump):
        old = PREFIX + "20260101T000000Z-0123456789abcdef.dump.aes"
        recent = old.replace("0101", "0102")
        def obj(key, days):
            return {"Key": key, "LastModified": datetime.now(timezone.utc) - timedelta(days=days)}
        self.pages.return_value = [{}, {"Contents": [obj("media/test", 31), obj(recent, 9),
                                    obj(PREFIX + "keep.txt", 50)]}, {"Contents": [obj(old, 11)]}]
        cycle(*self.args)
        self.s3.delete_object.assert_called_once_with(Bucket="bucket", Key=old)
        name = self.s3.put_object.call_args.kwargs["Key"]
        self.assertEqual(download(*self.args, name), b"PGDMPtest")
        with self.assertRaises(InvalidTag):
            download(self.s3, "bucket", AESGCM(b"x"*32), name)

    @patch("backup.subprocess.check_output", return_value=b"PGDMPtest")
    def test_corrupt_upload_blocks_cleanup(self, dump):
        self.s3.get_object.side_effect = lambda **kw: {"Body": io.BytesIO(b"x"*64)}
        with self.assertRaises(InvalidTag):
            cycle(*self.args)
        self.s3.get_paginator.assert_not_called()
        self.s3.delete_object.assert_not_called()

    @patch("backup.subprocess.check_output", side_effect=RuntimeError)
    def test_dump_error(self, dump):
        with self.assertRaises(RuntimeError):
            cycle(*self.args)
        self.s3.put_object.assert_not_called()
        self.s3.delete_object.assert_not_called()
