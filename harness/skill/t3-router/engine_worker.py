"""Detached parent of one local embedding process."""
import sys
import t3route

if __name__ == "__main__":
    t3route.supervise(sys.argv[1])
