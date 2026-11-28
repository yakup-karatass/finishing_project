# IPC protocol

Transport is local TCP carrying UTF-8 newline-delimited JSON `{type, payload}`.
The existing INIT/READY, STEP/STATE, ACTION/ACTION_ACK, STOP/FINISHED and ERROR
messages remain unchanged. ACTION validates/applies a custom routing batch
without advancing time; STEP advances time.

INIT already carries the full scenario. The optional `attack.random_seed`
passes through that serialization. External Python algorithms map to C++
`custom`. Attack configurations are validated by both Python and C++.

READY/STATE/FINISHED snapshots now include separate evaluation-only `security`.
Custom `application_statistics` adds `accounting_scope`, delivery, confirmed
drop breakdown and pending counters to the original send counters. Common
metrics add nullable `packets_pending`.

`get_security_statistics()` returns a typed model or None before a state exists
or when an old binary lacks telemetry. `get_application_statistics()` keeps
its dictionary interface and validates the ledger when `accounting_scope` is
present. **Rebuild before security experiments**; old binaries do not implement
the new attack model.

No attack fields are added to actor observations. The existing IPC message size
bound is unchanged; large-snapshot optimization remains future work.
