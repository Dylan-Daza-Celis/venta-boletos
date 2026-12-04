import re
import subprocess
from semantic.service.vocabulary import ROOT


def test_javascript_syntax_in_all_existing_pages_and_new_module():
    for file in (ROOT / "public").glob("*.html"):
        for script in re.findall(r"<script\b[^>]*>(.*?)</script>", file.read_text(encoding="utf-8"), re.DOTALL):
            result = subprocess.run(["node", "--check", "-"], input=script, text=True, capture_output=True, encoding="utf-8")
            assert result.returncode == 0, file.name + result.stderr
    for folder in (ROOT / "scripts", ROOT / "src", ROOT / "public"):
        for file in folder.glob("*.js"):
            result = subprocess.run(["node", "--check", "-"], input=file.read_text(encoding="utf-8"), text=True, capture_output=True, encoding="utf-8")
            assert result.returncode == 0, file.name + result.stderr
