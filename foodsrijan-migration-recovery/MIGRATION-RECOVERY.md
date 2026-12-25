# FoodSrijan Migration Recovery Evidence

## Status

The authoritative migration file was not found. No replacement migration was
created, no revision was reparented, and no database was stamped.

## Missing migration

- Filename: `20261127_phase_h_passkey_recovery_codes.py`
- Revision: `20261127_phase_h_passkey_recovery_codes`
- Dependent: `20261129_add_digital_reach.py`
- Current down revision declared by the dependent: `20261127_phase_h_passkey_recovery_codes`

## Authoritative-source search

Searched Windows-accessible locations and repository data:

- Local `development` branch and remote `origin/development`
- All local/remote tags and refs
- Git reflogs
- Git unreachable-object inventory
- Reachable commit object names and file contents
- Workspace directories and files under `C:\Users\Sujit Rajput` matching
  `digital-reach-clean`, `passkey`, `recovery`, and the missing revision

Not available in this Windows environment:

- The original Mac workspace
- The separate Mac `digital-reach-clean` workspace

## Candidate commit investigation

The following candidate SHAs were unavailable from the configured remote:

- `d14e4521cab8947c4154f129c477e142f771bc41`
- `0fc5dd8f922c14e9e945db37eb6314316e830cc1`
- `8c58772c0f87a5e05cad105ab7e6497759ef`
- `00036781d6fa83514a477efbbe3411fed6258ec7`

The candidate SHAs cannot be verified as authoritative from this environment.

## Migration graph result

Alembic cannot construct a valid graph because
`20261127_phase_h_passkey_recovery_codes` is referenced but absent. The graph
operation fails with `KeyError: '20261127_phase_h_passkey_recovery_codes'`.

No upgrade or downgrade rehearsal was performed because it would require an
invented parent or incomplete graph.

## Required Mac handoff

The owner must supply the exact original file or an authorized copy of the
Mac `digital-reach-clean` workspace. The handoff must include:

- Absolute source path
- Original migration contents
- Exact `revision`
- Exact `down_revision`
- Related migration dependencies
- Source commit SHA
- SHA-256 checksum

Do not integrate a generated or empty placeholder.
