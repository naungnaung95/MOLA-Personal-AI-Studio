from io import BytesIO
import os
import unittest
from unittest.mock import patch

import r2_check


class Missing(Exception):
    response = {"ResponseMetadata": {"HTTPStatusCode": 404}}


class TestProbe(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "AWS_ACCESS_KEY_ID": "fixture", "AWS_SECRET_ACCESS_KEY": "fixture",
            "R2_ENDPOINT": "https://" + "a"*32 + ".r2.cloudflarestorage.com",
            "R2_BUCKET": "mola-media"}))
        self.client = self.enterContext(patch("storage.client")).return_value
        self.client.head_object.side_effect = Missing
        self.client.get_object.side_effect = lambda **kw: {
            "Body": BytesIO(self.client.put_object.call_args.kwargs["Body"])}

    def test_round_trip(self):
        self.assertIsNone(r2_check.check())
        sent = self.client.put_object.call_args.kwargs
        self.assertEqual(sent["IfNoneMatch"], "*")
        self.assertRegex(sent["Key"], "^mola-checks/[0-9a-f]{48}$")
        for operation in (self.client.get_object, self.client.delete_object, self.client.head_object):
            operation.assert_called_once_with(Bucket="mola-media", Key=sent["Key"])

    def test_invalid_configuration(self):
        for name, value in (("R2_ENDPOINT", "https://example.org"), ("R2_BUCKET", "other"),
                            ("AWS_ACCESS_KEY_ID", ""), ("AWS_SECRET_ACCESS_KEY", " ")):
            with patch.dict(os.environ, {name: value}):
                self.assertTrue(r2_check.check())
        self.client.put_object.assert_not_called()

    def test_no_delete_on_failed_create(self):
        self.client.put_object.side_effect = RuntimeError("private-error")
        self.assertNotIn("private-error", r2_check.check())
        self.client.delete_object.assert_not_called()

    def test_cleanup_after_read_failure(self):
        self.client.get_object.side_effect = TimeoutError()
        self.assertIn("Read failed", r2_check.check())
        self.client.delete_object.assert_called_once()

    def test_mismatch(self):
        self.client.get_object.side_effect = None
        self.client.get_object.return_value = {"Body": BytesIO(b"wrong")}
        self.assertIn("did not match", r2_check.check())
        self.client.delete_object.assert_called_once()

    def test_unconfirmed_deletion(self):
        for error in (None, TimeoutError()):
            self.client.head_object.side_effect = error
            self.assertIn("Cleanup unconfirmed", r2_check.check())

    def test_fixed_provider_advice(self):
        for code, expected in (("AccessDenied", "Object Read & Write"),
                               ("SignatureDoesNotMatch", "Signature mismatch"),
                               ("InvalidAccessKeyId", "S3 Access Key ID"),
                               ("NoSuchBucket", "Bucket missing"),
                               ("private-code", "HTTP 403")):
            failure = RuntimeError("private-detail")
            failure.response = {"Error": {"Code": code, "Message": "private-message"},
                                "ResponseMetadata": {"HTTPStatusCode": 403}}
            self.client.put_object.side_effect = failure
            result = r2_check.check()
            self.assertIn(expected, result)
            self.assertNotIn("private", result)
        self.client.delete_object.assert_not_called()

    def test_no_arbitrary_http_status_in_output(self):
        failure = RuntimeError("private-detail")
        failure.response = {"ResponseMetadata": {"HTTPStatusCode": "private-status"}}
        self.assertNotIn("private", r2_check.diagnostic(failure))

    def test_read_and_cleanup_failures_reported_together(self):
        self.client.get_object.side_effect = TimeoutError()
        self.client.delete_object.side_effect = RuntimeError("private-detail")
        result = r2_check.check()
        self.assertIn("Read failed", result)
        self.assertIn("Cleanup unconfirmed", result)
        self.assertNotIn("private", result)
