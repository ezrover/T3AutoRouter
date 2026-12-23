"""Detached parent of one local embedding process."""
import sys
import engine

if __name__ == "__main__":
    engine.supervise(sys.argv[1])
