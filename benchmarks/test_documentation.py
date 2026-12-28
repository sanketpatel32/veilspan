"""Check copyable examples against the Python package without a CLI or downloads."""

import html
import json
import re
import runpy
from pathlib import Path
from statistics import median

import pytest

import veilspan

ROOT = Path(__file__).resolve().parents[1]


def _read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_coding_references_match_the_installed_release():
    reference = _read("llms.txt")
    assert (ROOT / "llm.txt").read_bytes() == (ROOT / "llms.txt").read_bytes()
    version = veilspan.__version__
    for name in ("README.md", "index.md", "llms.txt"):
        assert f"**{version}**" in _read(name), name
    assert _read("CHANGELOG.md").split("## ", 1)[1].split()[0] == version
    for public in ("AsyncRedact", "async_redact_structured", "async_redact_text"):
        assert public in reference and public in veilspan.__all__


def test_async_tables_match_the_recorded_trials():
    data = json.loads(_read("benchmarks/async-0.3.0.json"))
    report = _read("benchmarks/README.md").split("## Asyncio\n")[1].split("\n## ")[0]
    readme = (
        _read("README.md").split("## How much does async cost?")[1].split("\n## ")[0]
    )
    assert data["version"] == veilspan.__version__
    assert set(data["results"]) == {"inline", "async_1", "async_32", "async_100"}
    for mode, result in data["results"].items():
        assert len(result["trials"]) == data["rounds"]
        values = result["medians"]
        for key, value in values.items():
            assert value == median(t[key] for t in result["trials"]), (mode, key)
        rate = f"{values['records_s']:,.0f}"
        gap = values["longest_gap_ms"]
        assert f"| {rate} | {gap:.1f} ms |" in readme
        assert (
            f"| {rate} | {gap:.2f} ms | {values['cpu_ms']:.0f} ms | "
            f"{result['peak_wset_mib']:.2f} MiB |"
        ) in report


def test_http_results_match_the_published_release():
    data = json.loads(_read("benchmarks/web-0.3.0.json"))
    assert data["versions"]["veilspan"] == veilspan.__version__
    results = data["results"]
    assert set(results) == {
        "fastapi",
        "django_asgi",
        "django_wsgi",
        "flask",
        "starlette",
    }
    assert data["rounds"] * data["requests"] * len(results) == 50_000
    table = (
        _read("benchmarks/README.md").split("## HTTP endpoints\n")[1].split("\n## ")[0]
    )
    for result in results.values():
        assert len(result["trials"]) == data["rounds"]
        stats = result["medians"]
        for key, value in stats.items():
            assert value == median(trial[key] for trial in result["trials"])
        assert (
            f"| {stats['requests_s']:,.0f} | {stats['p50_ms']:.2f} ms | "
            f"{stats['p95_ms']:.2f} ms | {stats['cpu_ms_request']:.2f} | "
            f"{result['peak_wset_mib']:.2f} MiB |"
        ) in table


def _examples():
    for name in ("README.md", "index.md", "llms.txt"):
        pairs = re.findall(
            r"```python\n([^`]+)\n```\n\n```text\n([^`]+)\n```",
            _read(name),
        )
        assert pairs, f"Missing quickstart in {name}"
        if name == "llms.txt":
            assert len(pairs) == _read(name).count("```python"), (
                "Untested coding example"
            )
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
