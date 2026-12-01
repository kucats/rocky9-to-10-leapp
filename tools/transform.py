#!/usr/bin/env python3
"""Transform ELevate's AlmaLinux leapp data into Rocky Linux data.

ELevate (AlmaLinux) ships leapp-data-almalinux but no leapp-data-rocky,
so `leapp` cannot upgrade Rocky Linux 9 -> 10 out of the box. This
script rewrites the installed AlmaLinux data files in place so that
leapp-upgrade-el9toel10 targets Rocky Linux 10 instead:

  1. /etc/leapp/files/repomap.json
     - mapping targets almalinux10-* -> rocky10-* (sap/saphana dropped;
       Rocky has no SAP repos in the leapp target set used here)
     - every "repositories" entry is cloned with distro="rocky" so PES
       package->repository associations resolve for a Rocky system
  2. /etc/leapp/files/leapp_upgrade_repositories.repo
     - replaced with Rocky Linux 10 repo definitions (template file
       shipped next to this script / in /usr/share/leapp-data-rocky/)
  3. /etc/leapp/files/pes-events.json
     - repository references almalinux10-* -> rocky10-* (plain string
       replacement; without it ~19 core packages stay bound to the
       disabled Alma target repos and the DNF transaction check fails)
  4. Rocky Linux 10 RPM GPG key is placed in leapp's key directory,
     where the repo template points at it.

Originals are backed up once to /var/lib/leapp-data-rocky/backup/.
The script is idempotent: re-running it changes nothing.

Requires: leapp-data-almalinux and leapp-upgrade-el9toel10 installed.
Verified with leapp 0.21.0 / leapp-upgrade-el9toel10 0.25.0,
Rocky Linux 9.9 -> 10.3.
"""
import json
import os
import shutil
import sys
import urllib.request

FILES_DIR = "/etc/leapp/files"
BACKUP_DIR = "/var/lib/leapp-data-rocky/backup"
GPG_DIR = "/etc/leapp/repos.d/system_upgrade/common/files/rpm-gpg/10"
GPG_URL = "https://download.rockylinux.org/pub/rocky/RPM-GPG-KEY-Rocky-10"
DROP_SOURCES = {"sap", "saphana"}
ALMA_PREFIX = "almalinux10-"
ROCKY_PREFIX = "rocky10-"


def find_template():
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "leapp_upgrade_repositories.repo.tmpl"),
                 "/usr/share/leapp-data-rocky/leapp_upgrade_repositories.repo.tmpl"):
        if os.path.exists(cand):
            return cand
    sys.exit("ERROR: repo template not found")


def backup_once(name):
    src = os.path.join(FILES_DIR, name)
    dst = os.path.join(BACKUP_DIR, name)
    if os.path.exists(src) and not os.path.exists(dst):
        shutil.copy2(src, dst)
        print("backed up", name)


def transform_repomap():
    path = os.path.join(FILES_DIR, "repomap.json")
    with open(path, encoding="utf-8") as src:
        d = json.load(src)
    for m in d["mapping"]:
        entries = []
        for e in m["entries"]:
            if e["source"] in DROP_SOURCES:
                continue
            for k, lst in e["target"].items():
                e["target"][k] = [x.replace(ALMA_PREFIX, ROCKY_PREFIX)
                                  for x in lst]
            entries.append(e)
        m["entries"] = entries
    def has_rocky_block(repos, pesid):
        return any(r["pesid"] == pesid and
                   any(e.get("distro") == "rocky" for e in r["entries"])
                   for r in repos)

    new_repos = []
    for r in d["repositories"]:
        new_repos.append(r)
        if r["pesid"] in DROP_SOURCES:
            continue
        rocky_pesid = r["pesid"].replace(ALMA_PREFIX, ROCKY_PREFIX)
        if has_rocky_block(d["repositories"], rocky_pesid):
            continue
        rocky_entries = []
        for e in r["entries"]:
            c = dict(e)
            c["distro"] = "rocky"
            c["repoid"] = c["repoid"].replace(ALMA_PREFIX, ROCKY_PREFIX)
            rocky_entries.append(c)
        new_repos.append({"pesid": rocky_pesid, "entries": rocky_entries})
    d["repositories"] = new_repos
    with open(path, "w", encoding="utf-8") as dst:
        json.dump(d, dst, indent=1)
    print("repomap.json: targets -> rocky10-*, repositories cloned for rocky")


def transform_repo_file():
    dst = os.path.join(FILES_DIR, "leapp_upgrade_repositories.repo")
    shutil.copy2(find_template(), dst)
    print("leapp_upgrade_repositories.repo: Rocky Linux 10 definitions installed")


def transform_pes():
    path = os.path.join(FILES_DIR, "pes-events.json")
    with open(path, encoding="utf-8") as src:
        data = src.read()
    n = data.count(ALMA_PREFIX)
    if n:
        with open(path, "w", encoding="utf-8") as dst:
            dst.write(data.replace(ALMA_PREFIX, ROCKY_PREFIX))
    print("pes-events.json: %d repository references rewritten" % n)


def install_gpg_key():
    dst = os.path.join(GPG_DIR, "RPM-GPG-KEY-Rocky-10")
    if os.path.exists(dst):
        print("gpg key already present")
        return
    os.makedirs(GPG_DIR, exist_ok=True)
    with urllib.request.urlopen(GPG_URL, timeout=60) as r:
        key = r.read()
    with open(dst, "wb") as f:
        f.write(key)
    print("gpg key installed:", dst)


def main():
    for name in ("repomap.json", "pes-events.json",
                 "leapp_upgrade_repositories.repo"):
        if not os.path.exists(os.path.join(FILES_DIR, name)):
            sys.exit("ERROR: %s not found in %s — is leapp-data-almalinux "
                     "installed?" % (name, FILES_DIR))
    os.makedirs(BACKUP_DIR, exist_ok=True)
    for name in ("repomap.json", "pes-events.json",
                 "leapp_upgrade_repositories.repo"):
        backup_once(name)
    transform_repomap()
    transform_repo_file()
    transform_pes()
    install_gpg_key()
    print("Done. Next: nmcli connection migrate (if ifcfg is in use), "
          "then `leapp preupgrade`.")


if __name__ == "__main__":
    main()
