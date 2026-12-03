# Validation and quality

## Version 0.10.0 source discovery

The [0.10.0 source validation run](https://github.com/AronAxe/GraphPaper/actions/runs/47223733470) tests revision `96b7bbfd30f678a46df048a808bebf149e93c257`.

| Check | Recorded result |
|---|---|
| Linux Python 3.12 and 3.13 regression suites | 614 passed on each; Windows-only DPAPI test skipped |
| Windows Python 3.12 and 3.13 regression suites | 615 passed on each |
| Graph geometry tests | 6 passed on each platform |
| Real-HTTP browser workflows | All 9 suites passed: 102 checks, no JavaScript page errors |
| Local agent-bundle tests | 22 tests plus 25 subtests passed |

The [browser summary and individual reports](validation/v0.10.0/browser-summary.json) cover source discovery in all four modes, direct imports, partial failures, full-text upgrades, draft preservation, JEV decisions, Science confirmations, graph editing, voice reuse, exports and the existing writing workflows. The [visual tour](VISUAL-TOUR.md) presents actual captures from this version. The complete set contains 17 images, with [source, artifact and image checksums](images/screenshots-v0.10.json).

The live research API job in the same run used public test queries, no saved API keys and no model calls. Six of seven cases returned two usable real records: OpenAlex keywords, PubMed, arXiv, Crossref, Europe PMC and OpenAlex meaning search. Semantic Scholar returned HTTP 429 on anonymous access and is explicitly recorded as failed, not as zero matching literature. [Exact public-query results](validation/v0.10.0/scholarly-live.json).

The discovery tests cover all project modes, provider syntax, incomplete responses, record identity conflicts, atomic imports, actual source scope, saved writing briefs, current-query ordering, balanced JEV sampling, PICO cache invalidation, retained decisions after budget exhaustion, and one bounded meaning-search follow-up. Controlled provider/JEV fixtures verify program behavior; they do not measure scientific judgment quality.

The Windows ZIP is published only after the separate [release workflow](../.github/workflows/windows.yml) passes its source, browser, compiled-window and fresh downloaded-ZIP checks. Each [published release](https://github.com/AronAxe/GraphPaper/releases) links its exact build and validation run and archive checksum.

## Historical validation

The following versioned records describe earlier releases, not the current screenshot set.

## Version 0.9.0 source and browser checks

The [0.9.0 validation run](https://github.com/AronAxe/GraphPaper/actions/runs/47012542233) tests source revision `ae561e58f2c395fa7a1755f1195b8a09e7669ecd`, including the God nodes request-lifecycle fixes and bundled Graphify 0.9.125.

| Check | Recorded result |
|---|---|
| Linux Python regression suite | 493 passed; Windows-only DPAPI test skipped |
| Windows Python regression suite | 494 passed |
| Graph geometry tests | 6 passed |
| Real-HTTP browser workflows | All 8 suites passed |

The graph checks cover ranking across the full stored graph, unique-neighbor counts, read-only API/MCP access, edits and undo, dense-graph navigation, unsaved inspector text, and responses arriving after autosave or a trip to Home. Real upstream Graphify process tests use a controlled HTTP provider to exercise directions, parallel links, quotations, source provenance, model/reasoning routing and accounting. No paid model calls or private manuscripts are used.

The historical [0.9.0 image manifest](images/screenshots-v0.9.json) retains the source revision, artifact and checksums for that version's actual browser captures.

## Version 0.6.0 validation

The published v0.6.0 build corresponds to source `00cab75a2cfc13f541573be3bce14f0cc5b97684`. Its [GitHub-hosted release validation](https://github.com/AronAxe/GraphPaper/actions/runs/37807775156) completed successfully before publication.

| Check | Recorded result |
|---|---|
| Windows Python regression suite | 299 passed |
| Graph geometry tests | 6 passed |
| Real-HTTP browser workflows | All 7 suites passed |
| Compiled Windows native checks | 28 passed, including graph editing/undo, voice reuse, dialogs and save-on-close |

Provider and JEV responses were controlled synthetic fixtures; the results test routing, UI and storage rather than live editorial quality. No private project, model account or user computer was used. The [release](https://github.com/AronAxe/GraphPaper/releases/tag/v0.6.0) records the archive checksum. Its [versioned screenshot manifest](images/screenshots-v0.6.json) retains the capture provenance for that historical release.

## Version 0.4.0 validation

**252 automated Windows tests passed**; 1 permission-related test skipped. All **54 real-HTTP browser checks** passed, with no JavaScript page errors. The actual compiled Windows application passed **17 native checks**, including mode conversion, thesis/force controls, external Graphify, native Save As and pending-edit save before normal exit.

The packaged Python code for the changed modules was compared with the final source as semantic code objects; all UI assets were compared byte-for-byte. The Windows package includes the previously verified public Graphify and official Codex runtimes. No installed user project was changed.

A live Codex test generated argumentative angles from original synthetic evidence and voice samples, then drafted and reviewed a complete short argument. A separate opposing-position test confirmed the editorial policy does not choose which side the author should support. The first outline response was malformed JSON and was rejected; the successful continuation was a manually restarted test using the saved angles. No live JEV call or new user sign-in ceremony was performed. Deterministic tests inspect JEV voice/stance inputs separately.

The tests validate behavior and handoff, not a universal promise of perfect style or zero caveats. Source, browser, native, package and live-test evidence is under [validation/v0.4.0](validation/v0.4.0/). Other-platform results, when available, are the actual hosted CI results rather than inferred Windows coverage. Earlier reports below are historical.

## Version 0.3.1 validation

217 automated Windows tests passed (1 platform-permission skip). All 44 browser workflow checks passed, all 10 native-source checks passed, and all 15 checks against the actual compiled executable passed. The compiled-native checks include a real public Graphify worker with synthetic model transport, source provenance, native Save As and save-on-close.

Real Codex-backed extraction was verified separately with synthetic documents and the packaged Graphify worker, using the explicitly selected `gpt-6-luna` model at `low` reasoning. It used 1 model request(s), with no duplicate Native pass or API-key fallback. Exact outcomes, dependency versions and platform results are recorded in `docs/validation/v0.3.1`. This is not a claim of paid API testing for every provider or a macOS desktop build.

The legacy native-test waits were too short on some cold Windows runs. The harness now waits for actual extraction readiness and records export diagnostics while retaining bounded cancellation and shutdown checks. Earlier reports below are historical.

Passing software tests and producing a better article are different questions. This page keeps recorded release checks, live service checks and editorial evaluation separate.

## Recorded validation: GraphPaper 0.3.0

The [release summary](validation/v0.3.0/summary.json) records native Windows validation for the published 0.3.0 build. These are **recorded local-build results**, not a claim that every current GitHub Actions run passed.

| Check | Recorded result | Evidence |
|---|---|---|
| Automated Windows tests | 172 passed, 1 symlink-permission skip, 0 failures | [JUnit report](validation/v0.3.0/windows.xml) |
| Base browser workflow | 17 checks passed | [Report](validation/v0.3.0/browser-base.json) |
| Voice/folder/prose browser workflow | 9 checks passed | [Report](validation/v0.3.0/browser-studio.json) |
| Science/reasoning browser workflow | 13 checks passed | [Report](validation/v0.3.0/browser-science.json) |
| Native Windows source interface | 10 checks passed | [Report](validation/v0.3.0/native-source.json) |
| Actual compiled Windows interface | 10 checks passed | [Report](validation/v0.3.0/native-package.json) |
| Compiled backend/assets | Passed | [Report](validation/v0.3.0/package.json) |
| APA export rendering | Four synthetic manuscript pages visually inspected | [Scope](validation/v0.3.0/apa-render.json) |

The 39 browser checks reported no JavaScript page errors. The compiled native test exercises a Windows mouse interaction, bridge initialization, Science protocol editing, Connections, native Save As and persistence of a pending edit before normal process exit. It is not merely a request to a health endpoint.

## Live versus controlled tests

Browser/model fixtures are synthetic and labelled. They verify workflow behavior, not prose quality or scientific findings. The release checks did not complete a real user OAuth ceremony or make paid writing/JEV requests.

The [separate live metadata check](validation/v0.3.0/scholarly-live.json) succeeded for PubMed, arXiv, Crossref and Europe PMC. Anonymous Semantic Scholar returned HTTP 429; the failure was recorded rather than turned into zero results. This is a dated connectivity check, not a guarantee of current availability.

The bundled official Codex runtime received a signed-out protocol check. External Graphify execution was not exercised by a live run in the recorded release validation. Mock contract tests cannot establish continued availability of an external endpoint.

APA rendering used the same exporter source with synthetic material in LibreOffice on Linux, not Microsoft Word automation. Visual checks found and corrected blank-page and inherited-font issues. The final manuscript still needs inspection under the target journal’s requirements.

## Current CI status

The README’s quality badge is dynamic and links to the actual [quality workflow](https://github.com/AronAxe/GraphPaper/actions/workflows/quality.yml). It should not be replaced with a static “passing” label. A queued, skipped or failed hosted run is distinct from the recorded release results above.

The [Windows release workflow](../.github/workflows/windows.yml) requires the compiled native regression before artifact publication. Later CI rebuilds are not allowed to silently replace an existing verified release package. Checksums identify exact assets, not a general claim that all builds are identical.

## Evaluate the writing advantage

Compare GraphPaper with a strong direct-writing baseline using the same sources, models, target length and a comparable inference budget. Blind the evaluator to the generation route where practical.

For nonfiction, assess source support, reasoning, useful novelty, counterarguments, structure and author editing time. Count unsupported claims and misleading citations separately from style preferences.

For fiction, assess motivation, agency, canon consistency, scene causality, emotional progression, prose and the ending. Do not reward more generated explanation when it makes the story worse.

For Science, check search completeness claims, actual source access, screening decisions, reported study details, interpretation and references. A model-generated appraisal is not a validated bias assessment or meta-analysis.

Compare direct prompt, outline/review baseline, graph workflow without JEV and graph workflow with JEV. Keep one-source and large-corpus tasks separate. Avoid training a preference model and evaluating it on the same rated examples.

## Known limits

Source quotation matching does not prove truth or entailment. Claim review samples important statements rather than exhaustively certifying the manuscript. Graphs can contain plausible but spurious links. Fiction ledgers can become stale after revisions. Science searches are bounded; metadata and abstracts do not count as full-text appraisal.

There is no measured claim that GraphPaper outperforms every direct prompt, no trained global model of an author’s taste, no automatic journal approval and no guarantee that a protected prose edit preserves every nuance.

## Historical builds

Earlier results and bug reports remain in the [validation directory](validation/) and versioned release notes. The 0.2.0 native freeze exposed a gap in browser-only/startup testing; [0.2.1](RELEASE-0.2.1.md) added genuine native-window regression coverage. Historical limitations should not be mistaken for the status of a later tested build.
