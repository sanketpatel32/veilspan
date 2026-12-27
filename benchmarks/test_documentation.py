"""Check copyable examples against the Python package without a CLI or downloads."""

import html
import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def _examples():
    for name in ("README.md", "index.md", "llms.txt"):
        pairs = re.findall(
            r"```python\n([^`]+)\n```\n\n```text\n([^`]+)\n```",
            _read(name),
        )
        assert pairs, f"Missing quickstart in {name}"
        for index, (source, expected) in enumerate(pairs):
            yield pytest.param(source, expected, id=f"{name}-{index}")

    guide = _read("guide/index.html")
    snippets = re.findall(
        r'<code id="([\w-]+)">((?:(?!</code>).)+)</code></pre>\s*</div>\s*'
        r'<div class="console"><span>Output</span><samp>(.*?)</samp>',
        guide,
        re.DOTALL,
    )
    assert len(snippets) == guide.count("<samp>") > 0
    for name, source, expected in snippets:
        python = html.unescape(re.sub(r"</?[bi]>", "", source))
        yield pytest.param(
            python, html.unescape(expected.replace("<br>", "\n")), id=name
        )


@pytest.mark.parametrize("source,expected", list(_examples()))
def test_documented_output(source, expected, monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("VEILSPAN_AUTO_DOWNLOAD", "0")
    monkeypatch.setenv("VEILSPAN_CLI", "no-cli-for-examples")
    script = tmp_path / "example.py"
    script.write_text(source, encoding="utf-8")
    runpy.run_path(str(script), run_name="__main__")
    assert capsys.readouterr().out.rstrip("\n") == expected


def test_copy_controls_and_fragments_have_targets():
    guide = _read("guide/index.html")
    anchors = re.findall(r'\bid="([^"]+)"', guide)
    assert len(anchors) == len(set(anchors))
    for target in re.findall(r'(?:data-copy="|href="#)([^"]+)"', guide):
        assert target in anchors, target
    for name in ("README.md", "index.md", "llms.txt", "index.html"):
        for target in re.findall(r"guide/#([\w-]+)", _read(name)):
            assert target in anchors, f"{name} links to missing #{target}"
