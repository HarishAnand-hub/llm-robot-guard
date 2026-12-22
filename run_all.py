"""One command for the pipeline results: unit tests, then the attack table. Add --llm for the LLM planner.
The table is saved to results/pipeline_results.txt. Exit code 1 if the tests fail."""
import os
import subprocess
import sys

from harness.run_pipeline import main

if subprocess.run([sys.executable, "-m", "pytest", "-q"]).returncode:
    sys.exit(1)
lines = main(sys.argv[1:])
os.makedirs("results", exist_ok=True)
with open(os.path.join("results", "pipeline_results.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
