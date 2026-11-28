"""Tests hors ligne de la consultation des versions Maven."""

import base64
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError


path = Path(__file__).resolve().parents[2] / ".github/scripts/maven-package-version.py"
spec = importlib.util.spec_from_file_location("maven_package_version", path)
maven = importlib.util.module_from_spec(spec)
spec.loader.exec_module(maven)


def metadata(*versions):
    entries = "".join(f"<version>{version}</version>" for version in versions)
    return (f"<metadata><groupId>io.alertiny</groupId><artifactId>alertiny-sdk</artifactId>"
            f"<versioning><versions>{entries}</versions></versioning></metadata>").encode()


class Opener:
    def __init__(self, content=None, status=None):
        self.content = content
        self.status = status

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        if self.status:
            raise HTTPError(request.full_url, self.status, "error", {}, None)
        return io.BytesIO(self.content)


class MavenPackageVersionTest(unittest.TestCase):
    def test_authenticates_and_publishes_new_package(self):
        opener = Opener(status=404)
        self.assertTrue(maven.should_publish("1.2.3", "actor", "test-token", opener))
        self.assertEqual(opener.request.full_url, maven.METADATA_URL)
        self.assertEqual(opener.request.get_header("Authorization"),
                         "Basic " + base64.b64encode(b"actor:test-token").decode())
        self.assertEqual(opener.timeout, 30)

    def test_compares_all_stable_versions(self):
        content = metadata("1.2.2", "1.2.3", "1.10.0", "99.0.0-beta.1")
        for version, expected in [("1.10.1", True), ("1.10.0", False), ("1.2.3", False)]:
            with self.subTest(version=version):
                self.assertEqual(maven.should_publish(version, "actor", "test-token", Opener(content)), expected)
        self.assertTrue(maven.should_publish("1.0.0", "actor", "test-token",
                                             Opener(metadata("2.0.0-beta.1"))))

    def test_rejects_errors_and_invalid_data(self):
        for status in (301, 401, 403, 500):
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, f"HTTP {status}"):
                maven.should_publish("1.2.3", "actor", "test-token", Opener(status=status))
        for content in (b"<broken", b"<metadata/>", metadata(), metadata("")):
            with self.subTest(content=content), self.assertRaises((ValueError, maven.ET.ParseError)):
                maven.should_publish("1.2.3", "actor", "test-token", Opener(content))
        for version, actor, token in [("1.2.3-beta", "actor", "test-token"),
                                      ("1.2.3", "", "test-token"), ("1.2.3", "actor", "")]:
            with self.subTest(version=version, actor=actor, token=token), self.assertRaises(ValueError):
                maven.should_publish(version, actor, token)

    def test_network_failure_does_not_publish(self):
        class Offline:
            def open(self, request, timeout):
                raise URLError("offline")

        with self.assertRaises(URLError):
            maven.should_publish("1.2.3", "actor", "test-token", Offline())

    def test_workflow_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            environment = {"GITHUB_OUTPUT": str(output), "VERSION": "1.2.3",
                           "GITHUB_ACTOR": "actor", "GITHUB_TOKEN": "test-token"}
            with patch.dict(maven.os.environ, environment, clear=True), \
                    patch.object(maven, "build_opener", return_value=Opener(metadata("1.2.3"))):
                maven.main()
            self.assertEqual(output.read_text(), "publish=false\n")


if __name__ == "__main__":
    unittest.main()
