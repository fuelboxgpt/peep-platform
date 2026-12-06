# GD-01 candidate B: half-day screening of Python CEL implementations

Owner answer Q1 (2026-12-06): "Half-day screening of all three (Recommended)". The criteria come from CP Rev 1.1
§2.3: "licence, maintenance activity, sandbox properties, extension API". Measured on 2026-12-06 in the authoring
sandbox (Linux x86_64, Python 3.13), with throw-away scripts outside the repository. Package data comes from PyPI JSON
and wheel METADATA.

| Criterion | `cel-python` 0.5.0 (`celpy`) | `common-expression-language` 0.10.0 (`cel`) | `cel-expr-python` 0.1.4 |
|---|---|---|---|
| Licence | Apache-2.0 (LICENSE file; the metadata licence field is empty) | Apache-2.0 | Apache-2.0 |
| Releases | 0.1.0 (2021-05) … 0.5.0 (2026-01-31) | 16 releases, 0.1.1 (2024-04) … 0.10.0 (2026-09-15) | 4 releases, 0.1.1 (2026-02) … 0.1.4 (2026-11-06) |
| Implementation | Pure Python (lark parser) | Native extension wheels (language not checked) | Native extension wheels; repository github.com/cel-expr/cel-python (maintainer not checked) |
| Wheels | Pure Python | Linux, macOS, Windows (win32, win_amd64), cp311–cp314; sdist available | Linux, macOS, Windows (win_amd64), cp310–cp314; **no sdist** |
| Runtime dependencies | google-re2, jmespath, lark, pendulum, pyyaml | typer, rich, prompt-toolkit, pygments (for its CLI) | none declared |
| Python callables as functions | Yes (`functions=` dict) | Yes (`Context.add_function`) | Yes (typed `FunctionDecl`/`Overload` declarations) |
| `map` macro with nested closures | Yes | Yes | Yes |
| A Python exception inside a function | Raised to the caller | Raised to the caller as `RuntimeError` (and printed) | Becomes a CEL error value |
| Native `false && <error>` | `false` | `false` | `false` |
| CPU / cost limit exposed to Python | Not found | Not found | Not found |
| Re-usable compiled program | Yes | Yes (`cel.compile` → `Program.execute`) | Yes (`Env.compile` → `Expression.eval`) |
| Throughput, one extension call, warm | ~12,000 /s | ~1,900,000 /s (compiled program) | ~590,000 /s |

## Choice for the build: `common-expression-language` 0.10.0

- **Why.** It has the longest release record of the two native packages, an sdist, and Windows wheels (Part V Windows-local path). Its compiled programs are re-usable and fast. Its extension API is simple.
- **Downsides, carried into C7.** It brings four CLI dependencies, and their transitive set (see `results.json` C7). It has no exposed cost limit. Its function errors are printed to the console.
- **Why not the others.** `cel-python` is roughly 50–150 times slower per call and has five dependencies. `cel-expr-python` has typed declarations and no dependencies, but it is at 0.1.x, has no sdist, and its first release was in 2026-02.

All three behave the same on the point that decides the design: native CEL logic is two-valued with errors, and `false && error` is `false`. CP Rev 1.1 §2.4 predicted this ("Engine logic is two-valued with errors; UNKNOWN must be emulated"). So B uses PEEP K3 functions instead of CEL operators (owner answer Q2), whichever library is chosen.

## What the screening did not establish

- Upstream maintainers and activity beyond release dates.
- CEL-spec conformance of each library.
- The implementation language of each native package.
- Behaviour on Windows. Wheels exist; no install was attempted.
