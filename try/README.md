# Veilspan browser playground

[Open the live playground](https://sanketpatel32.github.io/veilspan/) to edit a fictional [support ticket](https://sanketpatel32.github.io/veilspan/#support), [bug report](https://sanketpatel32.github.io/veilspan/#bug), [intake form](https://sanketpatel32.github.io/veilspan/#intake) or [meeting note](https://sanketpatel32.github.io/veilspan/#notes). Review the output, select **Restore a reply**, edit the draft, then select **Restore details**. No AI service is connected.

The playground uses the same Structured Python code as [Veilspan 0.2.0 on PyPI](https://pypi.org/project/veilspan/0.2.0/). It keeps the original, hash-pinned test wheel for reproducibility. Its metadata can differ from the published wheel. [Run the same rules in Python](https://sanketpatel32.github.io/veilspan/guide/).

## Data handling and limits

- Use invented examples only. The playground runs Structured rules. It can miss free-form names, credentials and unexpected formats. It does not run Balanced, High Recall or the Desert Ant CLI.
- A dedicated worker loads static assets from this site, then calls `redact_structured` from the pinned preview wheel. Intake uses the healthcare profile. Other examples use general rules. The timer covers that single call and excludes downloads, startup and rendering. The initial result comes from a saved example. Selecting another example before loading Python also shows its saved output.
- The page passes plain strings to Python functions. Input never becomes source code, markup or a URL. The worker holds the mapping. Only the masked output and its display data come back until someone explicitly restores a draft. Edited messages and replies are never submitted to a server. The saved theme preference contains no message content.
- Editing replaces the previous mapping and hides any restored draft. **Clear** terminates the worker and clears the text fields. It cannot clear your system clipboard. A draft can include fabricated placeholders, so review a restored reply before using it.
- Each message and draft has a 2,000-character limit. The page reports longer inputs without truncating them. If the runtime fails, the page labels saved examples and disables copying and restoration until the retry succeeds.

## Runtime and licenses

The homepage starts with [verified sample output](../site/samples.js). On the first edit or reply, the playground loads about 13.6 MB of assets before compression. The files are hosted together to avoid third-party runtime calls. [SHA-256 checksums](vendor/SHA256SUMS) cover the delivered copies.

| Component | Version and source | Notices |
| --- | --- | --- |
| Veilspan | The preview wheel in `vendor/` includes its Python source. The worker verifies the wheel digest before import. | [Apache-2.0](../LICENSE) and [preview notice](vendor/veilspan-NOTICE.txt) |
| Pyodide | [314.0.8 package](https://www.npmjs.com/package/pyodide/v/314.0.8) and [corresponding source](https://github.com/pyodide/pyodide/tree/314.0.8) | [MPL-2.0](vendor/pyodide-314.0.8/Pyodide-LICENSE.txt) and [StackFrame and ErrorStackParser](vendor/pyodide-314.0.8/Stackframe-LICENSE.txt) |
| Python | [CPython 3.14.2](https://github.com/python/cpython/tree/v3.14.2) as compiled by Pyodide | [PSF and historical licenses](vendor/pyodide-314.0.8/CPython-LICENSE.txt) and [third-party notices](vendor/pyodide-314.0.8/CPython-third-party-LICENSE.txt) |
| Emscripten | [5.0.3 source](https://github.com/emscripten-core/emscripten/tree/5.0.3) | [Emscripten](vendor/pyodide-314.0.8/Emscripten-LICENSE.txt), [musl](vendor/pyodide-314.0.8/musl-LICENSE.txt), [compiler-rt](vendor/pyodide-314.0.8/compiler-rt-LICENSE.txt), [libc++](vendor/pyodide-314.0.8/libcxx-LICENSE.txt) and [libc++abi](vendor/pyodide-314.0.8/libcxxabi-LICENSE.txt) |
| Geist and Geist Mono | [Geist](https://github.com/vercel/geist-font) | [SIL Open Font License](../site/fonts/OFL.txt) |

## Verification

Run `node --test benchmarks/playground.test.cjs benchmarks/leaderboard.test.cjs` from the repository root with Node 24. Tests use the packaged runtime and wheel. They check the saved examples, Python snippets, restoration, input limits, asset integrity and leaderboard data.

When changing the runtime, use the matching version of [Pyodide’s core files](https://pyodide.org/en/stable/usage/downloading-and-deploying.html). Copy the loader, its source map, the JavaScript and WebAssembly modules, the standard library and lockfile from the same package. Keep the license texts and source links in sync. Replace the wheel and its notice together, update the integrity value in [worker.js](worker.js), and refresh the checksums. Verify the deployed site serves the module as JavaScript and the WebAssembly file as `application/wasm`. Check that browser traffic during editing and restoration contains no message data.
