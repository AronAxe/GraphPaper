# GraphPaper 0.11.1 — Model refresh and writing feedback

## Refresh the available models

The Windows package updates the official Codex runtime. Its bundled catalogue includes GPT-6.2 Sol and Astra. **Connections & settings → Refresh models** now restarts GraphPaper's catalogue connection and removes its model metadata cache before requesting the current list. It keeps the account credentials and configured model selections.

Model suggestions include the provider's display names and remain available when Connections is reopened for the same provider. Changing the connection clears incompatible suggestions. Model access still depends on the selected provider and account; catalogue metadata does not grant access to a model.

Graphify extraction also stops rejecting an explicitly selected model just because it is absent from an older catalogue when extraction reasoning is **Provider default**. It passes the selected ID through to Codex. Explicit reasoning overrides still require advertised capabilities; no older model is substituted.

## Writing choices reach System One

Choosing an angle in the normal article workflow now records an actual author preference in System One's local learning store. Compatible saved selections from earlier projects can be recovered without creating duplicate labels or replacing explicit Prefer/Reject feedback.

The System One panel distinguishes saved preferences and corrections from the optional learned angle ranker. A bounded set of actual preferred/rejected angle examples and corrections can guide later writing immediately within the same saved voice and mode (or the same project when no shared voice is applied). These preferences do not become evidence for the next topic. The ranker requires enough fully scored preferred and rejected examples across projects sharing a saved voice and writing mode, then must pass its existing held-out validation. Three generated articles alone do not satisfy that requirement. Generating prose is not treated as author approval, and these changes do not retrain JEV or the writing model's weights.

## Upgrade

Finish or cancel any running writing action and close GraphPaper before installing the new Windows ZIP. Extract the complete package into a new folder, keeping `_internal` beside `GraphPaper.exe`. Projects and the GraphPaper account remain in their normal local data directory. Open Connections, leave a custom Codex path blank to use the updated bundle, and select **Refresh models**.

See [Models and reasoning](CONNECTIONS.md), [System One learning](SYSTEM-ONE.md#reusable-feedback-and-local-learning), and [Troubleshooting](TROUBLESHOOTING.md).

## Validation

Regression coverage exercises stale model metadata, catalogue pagination, refresh propagation, and normal writing choices through the real application routes. Browser checks use explicit synthetic catalogues and make no paid model calls. The Windows archive is published only after the existing release checks and native package tests pass.
