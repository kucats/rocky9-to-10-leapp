# Rocky Linux 9 → 10 with Leapp

An experiment in upgrading Rocky Linux 9 to 10 in place with AlmaLinux ELevate
and Leapp. This is an independent project. [ELevate][elevate] no longer supports
Rocky Linux upgrades, and [Rocky Linux][rocky-upgrades] supports a fresh install
when moving between major versions.

The experimental RPM and its installed paths use the package name
`leapp-data-rocky`.

## Reported upgrade

| Item | Result |
| --- | --- |
| Date | 2026-12-01 |
| Source | Rocky Linux 9.9, fully updated |
| Target | Rocky Linux 10.3, kernel `6.12.0-264.21.1.el10_3` |
| Toolchain | Leapp 0.21.0, `leapp-upgrade-el9toel10` 0.25.0-2.el9.elevate.2 |
| Test VM | 1 vCPU, 1 GB RAM, 2 GiB swap, 20 GB disk |
| Before reboot | `leapp preupgrade` reported no inhibitors and both Leapp commands returned zero |
| After reboot | Rocky Linux 10.3 booted, networking and SSH worked, `dnf check` was clean, and systemd showed no failed units |

The test VM had SELinux disabled and used a local change to Leapp's memory
check. The upgrade initramfs ran for about 65 minutes. Use enough RAM to meet
Leapp's stock requirements when reproducing the experiment.

## What the transformer does

`tools/transform.py` works on installed ELevate data in `/etc/leapp/files/`.
It saves a copy of each original file on first run under
`/var/lib/leapp-data-rocky/backup/`, then applies these changes:

- **`repomap.json`** maps `almalinux10-*` targets to `rocky10-*`, drops
  SAP/SAP HANA source mappings, and adds entries for the Rocky distribution
  so Leapp can resolve package-to-repository associations.
- **`leapp_upgrade_repositories.repo`** comes from the template in `tools/`.
  Rocky mirrorlist names in that template include `BaseOS-10`,
  `AppStream-10`, `CRB-10`, `extras-10`, `HighAvailability-10`,
  `RT-10`, and `NFV-10`. The original experiment observed errors with the
  lowercased HighAvailability, RT, and NFV names.
- **`pes-events.json`** rewrites references from `almalinux10-*` to
  `rocky10-*`. This changed 1,659 references with the data used in the
  experiment. The maintainer reports that the scaffold's PES output matched
  the file used in the successful run byte for byte.

The script also downloads the Rocky Linux 10 RPM signing key if the key file
is absent. The template points to
`/etc/leapp/repos.d/system_upgrade/common/files/rpm-gpg/10/RPM-GPG-KEY-Rocky-10`
and enables package signature checks. The script uses the installed
`leapp-data-almalinux` package as input, so the repository does not need to
ship a copy of its PES data.

## Reproduction checklist

1. Use a disposable Rocky Linux 9 VM with working console access and a tested
   snapshot or full backup. Confirm Rocky 10 CPU compatibility (x86-64-v3 on
   x86-64), available disk, and Leapp's memory requirements. Fully update
   Rocky 9 and reboot before capturing the starting state.
2. Check the NetworkManager profiles. If they still use ifcfg, run
   `sudo nmcli connection migrate` and verify connectivity from the console
   before continuing.
3. Install ELevate and its AlmaLinux data following the [ELevate quickstart][quickstart].
   Record the exact installed RPM builds and hashes of the original Leapp
   data. The experiment used these package names:

   ```sh
   sudo dnf install https://repo.almalinux.org/elevate/elevate-release-latest-el9.noarch.rpm
   sudo dnf install leapp-upgrade-el9toel10 leapp-data-almalinux
   ```

4. Run the transformer from the repository root and inspect the changes to
   all three files. Verify the Rocky 10 signing key fingerprint against a
   trusted Rocky Linux source before proceeding.

   ```sh
   sudo python3 tools/transform.py
   ```

5. Run `sudo leapp preupgrade`. Read the full report, resolve any inhibitors,
   and check the proposed repositories and package changes. Investigate
   target-userspace errors in `/var/log/leapp/leapp-preupgrade.log`. Run
   `sudo leapp upgrade` only after reviewing the result.
6. Reboot after Leapp finishes successfully. Watch the upgrade from the
   console and verify the OS release, kernel, networking, SSH, `dnf check`,
   and `systemctl --failed`. Verify any changed SSH host key fingerprint
   from the console before updating `known_hosts`. The original VM retained
   its old EL9 kernels and Leapp packages after the upgrade.
7. Record input and output hashes, package versions, and sanitized reports.
   Test snapshot recovery on a disposable VM.

## Scope of verification

The successful upgrade covers one VM and package set. The current scaffold,
as packaged here, still needs an end-to-end VM run with the stock memory
check. SELinux enforcing, newer ELevate data, other CPU architectures and
package sets, and snapshot recovery remain unverified.

The transformer updates Leapp files in place, and package updates can
replace them. Its initial file backups only cover the modified data files.
The included RPM spec is experimental. It runs the transformer on install
and attempts to restore the saved files on erase. CI tests install and erase
against fixture data inside a Rocky 9 container. This does not exercise a
real host migration or recovery. Use the VM snapshot to recover from a
failed OS upgrade.

## CI and experimental releases

[GitHub Actions](https://github.com/kucats/rocky9-to-10-leapp/actions)
runs the transformer tests on Python 3.9 and 3.13, and builds and smoke-tests
the RPM on Rocky Linux 9 using x86-64 and Arm64 containers. CI uploads the
x86-64 job's noarch RPM, source RPM, and SHA-256 checksums. Arm64 coverage
applies to packaging and the transformer, not the OS migration.

A `vMAJOR.MINOR.PATCH` tag matching the spec version publishes those
artifacts as a GitHub prerelease after all checks pass. CI does not run
Leapp or reboot a host. RPMs are unsigned experimental builds for test VMs.

## License

[Apache License 2.0](LICENSE). The transformer uses installed
[AlmaLinux leapp-data][leapp-data] as its input.

[elevate]: https://almalinux.org/elevate/
[rocky-upgrades]: https://docs.rockylinux.org/guides/update_versions/
[quickstart]: https://wiki.almalinux.org/elevate/ELevate-quickstart-guide
[leapp-data]: https://github.com/AlmaLinux/leapp-data
