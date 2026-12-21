from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import tempfile

class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside = False
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            self.inside = True
    def handle_endtag(self, tag):
        if tag.lower() == "script":
            self.inside = False
    def handle_data(self, data):
        if self.inside:
            self.parts.append(data)

html = Path("app/index.html").read_text(encoding="utf-8")
parser = Scripts()
parser.feed(html)
if not parser.parts:
    raise SystemExit("No inline JavaScript found in app/index.html")
node = shutil.which("node")
if not node:
    print("Node.js not found; skipped JavaScript syntax check.")
else:
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as f:
        f.write("\n".join(parser.parts))
        path = f.name
    subprocess.run([node, "--check", path], check=True)
    Path(path).unlink(missing_ok=True)
    print("UI JavaScript syntax check passed.")
