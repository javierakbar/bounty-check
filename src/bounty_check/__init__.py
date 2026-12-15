"""bounty-check: vet bug bounty programs before you spend time on them."""

__version__ = "0.1.0"

from .core import Program, Verdict, evaluate, load_programs

__all__ = ["Program", "Verdict", "evaluate", "load_programs", "__version__"]
