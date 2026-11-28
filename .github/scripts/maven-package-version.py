import base64
import os
import re
import sys
import xml.etree.ElementTree as ET
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener


METADATA_URL = "https://maven.pkg.github.com/remiv1/alertiny-SDK/io/alertiny/alertiny-sdk/maven-metadata.xml"
STABLE_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def should_publish(version, actor, token, opener=None):
    if not actor or not token or not STABLE_VERSION.fullmatch(version or ""):
        raise ValueError("Configuration ou version stable X.Y.Z invalide")

    credentials = base64.b64encode(f"{actor}:{token}".encode()).decode()
    request = Request(METADATA_URL, headers={"Authorization": f"Basic {credentials}"})
    try:
        with (opener or build_opener(NoRedirect())).open(request, timeout=30) as response:
            root = ET.fromstring(response.read())
    except HTTPError as error:
        if error.code == 404:
            return True
        raise ValueError(f"Consultation GitHub Packages impossible : HTTP {error.code}") from error

    versions = root.find("./versioning/versions")
    if (root.tag != "metadata" or root.findtext("groupId") != "io.alertiny"
            or root.findtext("artifactId") != "alertiny-sdk" or versions is None
            or not list(versions) or any(child.tag != "version" or not child.text for child in versions)):
        raise ValueError("Réponse GitHub Packages inattendue")
    published = [tuple(map(int, child.text.split("."))) for child in versions
                 if STABLE_VERSION.fullmatch(child.text)]
    return not published or tuple(map(int, version.split("."))) > max(published)


def main():
    output = os.environ.get("GITHUB_OUTPUT")
    if not output:
        raise ValueError("Configuration ou version stable X.Y.Z invalide")
    publish = should_publish(os.environ.get("VERSION"), os.environ.get("GITHUB_ACTOR"),
                             os.environ.get("GITHUB_TOKEN"))
    print(f"Version locale : {os.environ['VERSION']} ; publication : {str(publish).lower()}")
    with open(output, "a", encoding="utf-8") as file:
        file.write(f"publish={str(publish).lower()}\n")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, ET.ParseError, OSError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
