#!/usr/bin/env python3
from __future__ import annotations

import sys
import os
from pathlib import Path

import uvicorn


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    uvicorn.run("prahari_human_behavior.api:app", host="127.0.0.1", port=int(os.environ.get("PORT", "8877")), reload=False)
