import unittest
from unittest.mock import patch
from uuid import uuid4
import wavespeed as wave


class WaveSpeedTests(unittest.TestCase):
    def test_wire_format(self):
        request = wave.WaveRequest(model="wan22", key=uuid4(), project=uuid4(),
                                   image=uuid4(), prompt=" Pan left ")
        task = request.task("https://bucket.invalid/image")
        self.assertEqual(task, {"prompt":"Pan left", "image":"https://bucket.invalid/image"})
        with patch("wavespeed.request", return_value={"id":"job-1"}) as call:
            self.assertEqual(wave.submit(task), "job-1")
            call.assert_called_once_with("/wavespeed-ai/wan-2.2/i2v-5b-720p", task)
        with patch("wavespeed.request", return_value={"status":"processing"}) as call:
            self.assertIsNone(wave.poll("job-1"))
            call.assert_called_once_with("/predictions/job-1/result")
        with patch("wavespeed.request", return_value={"status":"completed","outputs":["https://cdn.invalid/v"]}), \
                patch("wavespeed.download", return_value=b"video") as fetch:
            self.assertEqual(wave.poll("job-1"), b"video")
            fetch.assert_called_once_with("https://cdn.invalid/v")

    def test_forbidden_results(self):
        for url in ("http://example.org/", "https://127.0.0.1/", "https://169.254.169.254/",
                    "https://a@example.org/", "https://example.org:83/"):
            with self.assertRaises(ValueError):
                wave.download(url)
        with self.assertRaises(ValueError):
            wave.validate(b"not video")
        with self.assertRaises(ValueError):
            wave.poll("../balance")
