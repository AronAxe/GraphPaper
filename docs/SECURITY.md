# Privacy and security

GraphPaper is a single-user local desktop application. Local-first describes where the project is stored and who controls actions; it does not mean a selected cloud model runs offline.

## What stays on the device

The SQLite database holds source text, manuscripts, settings, extraction cache and revisions, plus retrieved research records, actual search logs and cached query responses. Project folders hold Inbox material and preserved originals. This content is **not database-encrypted**. Use OS account protections, disk encryption and appropriate backups for confidential work.

Project JSON backups include source text. Research packages include the manuscript, protocol and evidence metadata. Treat both as documents that may contain sensitive information; they are not anonymized automatically.

## Credential storage

Windows API credentials use DPAPI rather than plaintext storage. Other systems can use an available OS keyring; otherwise keys remain session-only. The interface receives presence/status flags, not the saved API secrets, and project exports do not include them.

Codex manages its own sign-in state in GraphPaper’s separate `codex-account` directory. Do not treat that directory as an ordinary shareable project folder. Signing out there does not automatically sign out unrelated Codex installations. DPAPI-protected keys may not be portable to a different Windows account or computer.

Do not paste tokens into manuscript prompts, source documents, command examples or public screenshots. Environment-provided credentials used for development deserve the same protection.

## When network requests happen

| Action | What may leave the device |
|---|---|
| Cloud extraction, drafting, review, voice learning or prose editing | Task-relevant project text sent to the selected writing provider |
| JEV decisions | The candidate/evidence or editorial state required for the decision |
| Public URL import / author-page discovery | The requested URL and ordinary network request information |
| Basic database or OpenAlex meaning search | Topic/query text, selected filters and ordinary request information sent to the selected databases; a service key when configured |
| Smart search / rank retrieved papers | The topic, research criteria and retrieved titles/abstracts needed for JEV relevance or coverage judgments |
| Plan search queries | The topic and search plan sent to the configured extraction/writing model; optional proposed-query judgments through JEV |
| Open full-text retrieval | Requested identifiers or document URLs; optional JEV prioritization uses the relevant research question and retrieved record context |
| Codex browser sign-in | The official account-authentication flow handled by Codex |
| External Graphify subprocess | Enabled non-voice source text and a temporary loopback credential; inference is routed by GraphPaper |

Cloud model requests, including JEV, require the permission to send selected content to providers. **Search databases** and OpenAlex **Meaning search** are explicit database requests and work without that AI permission or a model key. They transmit the topic/query to the selected research services; they do not call a writing model or JEV. Manual uploads and Inbox import do not themselves invoke AI.

Smart search or explicit ranking sends the relevant retrieved context to JEV only when invoked with a configured, authorized connection. It does not automatically send the manuscript or voice-training library for source relevance, and saved writing preferences are excluded from those judgments. A confident smart-search decision can make one additional OpenAlex meaning request for the same topic within the user's selected providers and query constraints. Opening the research desk or reading saved results makes no model call. Provider processing, retention, account and rate-limit policies still apply. The app has no analytics or hidden automatic publishing.

Search logs record submitted queries, filters, timestamps, cache reuse, limits and provider failures. They can reveal a private research topic even without manuscript text. Service credentials use the protected vault, are not stored in these logs or project exports, and are not passed to JEV as search context. [Search behavior and provenance](SOURCE-DISCOVERY.md).

## Local interface protections

The backend binds to an ephemeral **127.0.0.1** port, not the LAN. API access uses a per-session HttpOnly/SameSite cookie, a custom header and Origin/Host checks. The interface escapes imported text and generated output, uses a restrictive Content Security Policy and does not execute model-provided code.

The native bridge exposes four explicit methods rather than recursively exposing database, runner or Windows objects. Save-before-close dispatches without blocking the Windows message loop. These boundaries prevent the known native interaction defect; they are not a defense against malicious software already running as your user.

Do not expose the local service through a public reverse proxy or change it into a multi-user hosted deployment without a separate security design.

## Files and public URLs

Ingestion enforces limits and checks supported types. Public article retrieval validates network destinations, rejects private/loopback/link-local addresses, pins a validated address and rechecks redirects. It does not use your authenticated browser cookies or bypass access controls.

The **model endpoint** is deliberately different: localhost is permitted for local inference. Only enter a provider URL you trust with the associated credential.

Inbox import checks stable files and rejects unsafe filesystem cases such as symlinks. Those checks do not turn an untrusted downloaded program into a safe attachment. Imported documents remain untrusted data for model prompts.

## Optional executables and release integrity

The included public Graphify runtime runs as an owned child process with a temporary configuration home. It receives source text and a job-specific loopback credential, not real provider or OAuth credentials. Inference passes through GraphPaper and shares its request accounting. Native process cleanup is lifecycle management, not a hostile-code sandbox: a custom executable is still an explicit trust choice. See [external Graphify](UPDATE-0.3.1.md).

The Windows release bundles an official Codex runtime with version and checksum provenance. `SHA256SUMS.txt` identifies the exact application ZIP. The GraphPaper binary is unsigned; a checksum is not a signed publisher identity or an independent audit.

## Sharing and reporting

Before sharing a log, screenshot or project, remove credentials, confidential writing and personal data. Report ordinary reproducible defects through [Issues](https://github.com/AronAxe/GraphPaper/issues). Use an established private contact route to the repository maintainer for a security-sensitive report; do not publish active credentials or an exploit against someone’s live installation.

This documentation describes implemented safeguards and their limits, not a formal penetration-test certification. [Validation scope →](QUALITY.md)

## Downloaded Windows runtime files

The v0.7.1 frozen build embeds an allowlist of exact DLL paths and SHA-256 hashes for Python.NET, clr-loader and pywebview. The desktop startup checks files against it and asks explicit native consent before removing Internet/Restricted-zone alternate-stream marks. It rejects missing, changed, traversing, linked or junction-backed runtime paths and rechecks after the dialog. It never recursively unblocks the application directory, changes global .NET trust, disables antivirus, or unblocks project sources. Checksums establish consistency with the already-launched executable, not publisher authentication. The unsigned-release trust decision remains with the user.
