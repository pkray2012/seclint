"""seclint — one command that runs every config auditor in the fleet and merges
the evidence into a single SARIF document.

The point is not to add a 26th linter. It is to stop asking a human (or an
agent) to pick the right linter out of 26, and to make two engines agreeing on
the same line visible as one corroborated finding.
"""

from .__about__ import __version__

__all__ = ["__version__"]