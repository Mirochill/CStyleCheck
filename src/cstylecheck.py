#!/usr/bin/env python3
"""
cstylecheck.py
====================
Embedded C Style Compliance Checker for GitHub Actions / pre-commit hooks.

Usage
-----
  python cstylecheck.py [OPTIONS] <file1.c> [file2.h ...]
  python cstylecheck.py --options-file options.txt [overrides ...]
  python cstylecheck.py --version
  python cstylecheck.py --help

  Key options (see --help for the full list):
    --config PATH          YAML config file (default: rules.yml)
    --options-file FILE    Read options from FILE (one per line, # = comment)
    --defines FILE         Project macro/type substitution file
    --aliases FILE         Module alias prefix file
    --exclusions FILE      Per-file rule exclusion YAML
    --include GLOB         Glob pattern to scan (repeatable)
    --exclude GLOB         Glob pattern to exclude (repeatable)
    --output-format FORMAT Output format: text (default), json, or sarif
    --baseline-file FILE   Suppress violations present in a saved baseline
    --write-baseline FILE  Write all current violations to FILE, exit 0
    --github-actions       Emit GitHub Actions ::error/::warning annotations
    --warnings-as-errors   Promote all warnings and info to errors
    --summary              Print violation summary table (text mode only)
    --log FILE             Write all output to FILE as well as stdout
    --version              Print tool name and version then exit 0
    --help                 Print this help text then exit 0

Exit codes
----------
  0  Clean (or --version / --help / --write-baseline)
  1  One or more errors found (or warnings promoted by --warnings-as-errors)
  2  Configuration / invocation error

Checks performed (driven by rules.yml)
----------------------------------------------------
  Variables
    - Scope-aware: global (g_ prefix), file-static (s_ prefix), local,
      parameter — each with independent case and module-prefix rules.
    - Pointer variables:  single *  → local part must start with p_
    - Double pointers:    **        → local part must start with pp_
    - Boolean variables:  bool/_Bool → local part must start with b_
    - Handle variables:   configured types → local part must start with h_
    - Prefix ordering:    [g_][p_|pp_][b_|h_] when multiple prefixes apply
    - No embedded numbers in variable names (configurable, default off)
    - Min-length and max-length enforcement (YAML configurable).

  Functions
    - Module prefix required on all public definitions.
    - Body style: object_verb (e.g. uart_BufferRead), configurable to
      verb_object or lower_snake; single-word verb also accepted.
    - Static functions may require a configured prefix (e.g. prv_) via
      functions.static_prefix when enabled.
    - Allowed abbreviations and object-exclusion lists in YAML.
    - Min-length and max-length enforcement (YAML configurable).

  Constants and macros
    - UPPER_SNAKE_CASE required; configurable exempt_patterns for RTOS
      names, leading-__ compiler macros, etc.
    - Module prefix required.
    - Min-length and max-length enforcement.

  Types
    - Enum type: lower_snake + _t suffix.
    - Enum members: UPPER_SNAKE, prefixed with the type name (minus suffix),
      converted to member case.
    - Typedef: UPPER_SNAKE + _T suffix.  Multi-token base types (e.g.
      typedef unsigned int UINT_T) are correctly detected.
    - Struct tag: lower_snake + _s suffix; members lower_snake.

  Include guards
    - Pattern {FILENAME_UPPER}_{EXT_UPPER}_ or #pragma once accepted.

  Yoda conditions (BARR-C)
    - In == and != comparisons the constant must be on the left:
      if (NULL == p_buf) is correct; if (p_buf == NULL) is a violation.

  Reserved names (BARR-C 6.1.a / 7.1.a-b)
    - No identifier may shadow a C/C++ keyword or C standard library name.
    - Extended via --banned-names FILE for project-specific banned names.
    - Per-file exceptions via --exclusions (disable rule 'reserved_name').

  Miscellaneous
    - Magic numbers flagged; #define RHS, array indices, return values exempt.
    - Unsigned literal suffix (U/u) required on numeric constants.
    - Line length and indentation style checked on non-comment lines.
    - Comment spell-check (opt-in, disabled by default).

  Cross-file sign compatibility
    - Unsigned literals (e.g. 100U) passed to signed-typed parameters,
      and signed literals passed to unsigned parameters, are flagged.
    - typedef chains resolved (typedef signed char int8_t → signed).
    - plain_char_is_signed option controls char treatment (default: signed).
"""

from __future__ import annotations

import argparse
import fnmatch
import glob as glob_mod
import os
import re
import shlex
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Generator, List

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required: pip install pyyaml")

# [content unchanged omitted for brevity]

_CASE_PATTERNS = {
    "lower_snake": re.compile(r"^[a-z][a-z0-9_]*$"),
    "upper_snake": re.compile(r"^[A-Z][A-Z0-9_]*$"),
    "camel":       re.compile(r"^[a-z][a-zA-Z0-9]*$"),
    "pascal":      re.compile(r"^[A-Z][a-zA-Z0-9]*$"),
    "lower":       re.compile(r"^[a-z][a-z0-9]*$"),
    "upper":       re.compile(r"^[A-Z][A-Z0-9]*$"),
}
