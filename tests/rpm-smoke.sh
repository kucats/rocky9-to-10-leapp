#!/usr/bin/env bash
# Run only in a fresh test container. The RPM scriptlets use absolute paths.
set -euo pipefail

package=$1
fixture_dir=/etc/leapp/files
key_dir=/etc/leapp/repos.d/system_upgrade/common/files/rpm-gpg/10
originals=$(mktemp -d)
trap 'rm -rf "$originals"' EXIT
test ! -e "$fixture_dir"
test ! -e "$key_dir"
PYTHONPATH=tests:. python3 - "$fixture_dir" "$key_dir" <<'PY'
from pathlib import Path
import sys
from test_transform import FIXTURE_KEY, KEY_NAME, write_fixture

write_fixture(Path(sys.argv[1]))
key_path = Path(sys.argv[2]) / KEY_NAME
key_path.parent.mkdir(parents=True)
key_path.write_bytes(FIXTURE_KEY)
PY
cp "$fixture_dir/"* "$originals/"

test "$(rpm -qp --qf '%{NAME} %{ARCH} %{LICENSE}' "$package")" = "leapp-data-rocky noarch Apache-2.0"
rpm -qpl "$package" | grep -Fx /usr/share/licenses/leapp-data-rocky/LICENSE
# Substitute fixtures for ELevate's dependencies, but run the real scriptlets.
rpm -i --nodeps "$package"
diff -u tools/leapp_upgrade_repositories.repo.tmpl "$fixture_dir/leapp_upgrade_repositories.repo"
grep -Fq rocky10-baseos "$fixture_dir/repomap.json"
grep -Fxq '{"repositories": ["baseos", "rocky10-baseos"]}' "$fixture_dir/pes-events.json"

rpm -e leapp-data-rocky
diff -r "$originals" "$fixture_dir"
