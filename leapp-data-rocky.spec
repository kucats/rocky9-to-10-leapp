Name:           leapp-data-rocky
Version:        0.1.0
Release:        1%{?dist}
Summary:        Rocky Linux 9 -> 10 data for Leapp (ELevate), generated from leapp-data-almalinux
License:        Apache-2.0
URL:            https://github.com/kucats/rocky9-to-10-leapp
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch
Requires:       leapp-data-almalinux
Requires:       leapp-upgrade-el9toel10
Requires:       python3

%description
ELevate ships leapp data for AlmaLinux but not for Rocky Linux, so an
in-place `leapp upgrade` from Rocky Linux 9 to 10 is not possible out
of the box. This package installs a transformer that rewrites the
installed AlmaLinux data files (repomap, PES events, target repository
definitions) into their Rocky Linux equivalents and adds the Rocky
Linux 10 GPG key to leapp's key directory.

Originals are backed up to /var/lib/leapp-data-rocky/backup/ and are
restored when this package is erased.

Experimental. See the README for the reported Rocky Linux 9.9 -> 10.3
upgrade and limits of the verification.

%prep
%autosetup

%build

%install
mkdir -p %{buildroot}/usr/share/leapp-data-rocky
install -m 0755 tools/transform.py %{buildroot}/usr/share/leapp-data-rocky/transform.py
install -m 0644 tools/leapp_upgrade_repositories.repo.tmpl %{buildroot}/usr/share/leapp-data-rocky/

%post
/usr/share/leapp-data-rocky/transform.py

%postun
if [ $1 -eq 0 ]; then
  for f in repomap.json pes-events.json leapp_upgrade_repositories.repo; do
    if [ -f /var/lib/leapp-data-rocky/backup/$f ]; then
      cp -f /var/lib/leapp-data-rocky/backup/$f /etc/leapp/files/$f
    fi
  done
  rm -f /etc/leapp/repos.d/system_upgrade/common/files/rpm-gpg/10/RPM-GPG-KEY-Rocky-10
fi

%files
%license LICENSE
/usr/share/leapp-data-rocky/transform.py
/usr/share/leapp-data-rocky/leapp_upgrade_repositories.repo.tmpl

%changelog
* Tue Dec 01 2026 leapp-data-rocky contributors - 0.1.0-1
- Initial scaffold based on one reported Rocky Linux 9.9 -> 10.3 upgrade.
