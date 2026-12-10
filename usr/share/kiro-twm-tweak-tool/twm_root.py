#!/usr/bin/env python3
"""Root helper, run via pkexec: install the rebuilt chadwm at the one fixed path /usr/local/bin/chadwm.

Every root action of the tool goes through this script (the ohmychadwm-tweak-tool ott_root.py pattern).
"""

import argparse
import os
import shutil
import sys

INSTALL_PATH = "/usr/local/bin/chadwm"


def main():
    """Install the built chadwm to /usr/local/bin/chadwm; nothing else."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-chadwm", metavar="FILE", required=True, help="built chadwm to install to " + INSTALL_PATH)
    args = parser.parse_args()
    src = os.path.realpath(args.install_chadwm)
    if os.path.basename(src) != "chadwm" or not os.path.isfile(src):
        parser.error(f"not a built chadwm binary: {args.install_chadwm}")
    os.makedirs(os.path.dirname(INSTALL_PATH), exist_ok=True)
    tmp = INSTALL_PATH + ".twm-tmp"
    shutil.copyfile(src, tmp)
    os.chmod(tmp, 0o755)
    os.replace(tmp, INSTALL_PATH)  # atomic, safe while the old binary is running
    return 0


if __name__ == "__main__":
    sys.exit(main())
