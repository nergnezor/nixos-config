# Fast NixOS rebuilds

Prioritize short rebuilds when adding or updating packages on any host.

1. Prefer the standard package from the system's locked nixpkgs when a trusted binary cache provides it. Keep custom settings in configuration or a small wrapper when possible.
2. If the package would compile locally, check for an official prebuilt release. Pin its version and hash, verify the upstream checksum and preserve required desktop, driver and permission integrations.
3. Build from source when the binary options cannot meet the requirements. Explain why and what changes will trigger a rebuild.

Before finishing a package change, run `nix build --dry-run --no-link .#nixosConfigurations.<host>.config.system.build.toplevel` for each affected host. Check for new source builds, including transitive dependencies. Distinguish compilation from unpacking binaries and generating system files. An output already in the local store does not prove a cache carries it.
