"""Container-compatible entry point for the private Golden Seed utility.

The implementation remains in ``scripts.golden_seed`` so it can also be
invoked directly from a checked-out Content API workspace.
"""

from scripts.golden_seed import *  # noqa: F401,F403
from scripts.golden_seed import main


if __name__ == "__main__":
    main()
