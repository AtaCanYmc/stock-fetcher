"""Verify the installed console script's offline output and exit status."""

import subprocess
import sys
from importlib.metadata import version


def main() -> None:
    executable = sys.argv[1]
    result = subprocess.run(
        [executable, "version"], capture_output=True, text=True, timeout=10, check=True
    )
    assert f"stock-fetcher version {version('stock-fetcher')}" in result.stdout, result

    result = subprocess.run(
        [executable, "search", "invalid!provider", "sky", "--format", "json"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 1, result
    assert result.stdout == "", result
    assert "invalid!provider" in result.stderr, result


if __name__ == "__main__":
    main()
