"""Entry point: serves `harness.solve` over the PLE serve protocol on `$PORT`.

The agent loop, its tools, checks and context management live in `harness.py`.
"""

import harness
import taskbridge

if __name__ == "__main__":
  taskbridge.run(harness.solve)
