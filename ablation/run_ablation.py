#!/usr/bin/env python3
"""
Ablation study: sensitivity of baseline results to definitions.dfy.

1. Identifies which baseline-verified problems reference definitions from definitions.dfy
2. Strips include directives from pure-arithmetic problems and re-verifies
3. Reports which definitions the remaining problems depend on
"""

import json, re, os, subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

DAFNY = os.environ.get("DAFNY_PATH", os.path.expanduser("~/dafny/dafny"))

# Functions/types defined in definitions.dfy that problems might reference
DISTINCTIVE_DEFS = {
    'pow', 'prod', 'sum', 'abs', 'exp', 'log', 'cos', 'sin', 'pi', 'sqrt',
    'floor', 'ceil', 'factorial', 'prime', 'gcd', 'lcm', 'logb', 'tan',
    'choose', 'range', 'filter', 'digits', 'of_digits', 'divisors',
    'irrational', 'rpow', 'is_least', 'is_greatest', 'replicate',
    'norm', 'norm_sq',
}

MODULE_PREFIXES = {'Int', 'Real', 'Rat', 'Complex'}

def get_used_defs(content):
    """Return set of definitions.dfy names referenced in a problem file."""
    body = re.sub(r'include\s+"[^"]*"', '', content)
    body = re.sub(r'//.*', '', body)
    used = set()
    for name in DISTINCTIVE_DEFS:
        if re.search(r'\b' + re.escape(name) + r'\b', body):
            used.add(name)
    for m in re.finditer(r'\b(Int|Real|Rat|Complex)\.(\w+)', body):
        used.add(f"{m.group(1)}.{m.group(2)}")
    return used

def strip_includes(content):
    """Remove include directives for definitions.dfy and library.dfy."""
    content = re.sub(r'include\s+"[^"]*definitions\.dfy"\s*\n?', '', content)
    content = re.sub(r'include\s+"[^"]*library\.dfy"\s*\n?', '', content)
    content = re.sub(r'import\s+opened\s+(Int|Real|Rat|Complex)\s*\n?', '', content)
    return content

def verify_stripped(fpath):
    """Verify a problem file with includes removed."""
    with open(fpath) as f:
        content = f.read()
    stripped = strip_includes(content)
    tdir = os.path.dirname(fpath)
    tfile = os.path.join(tdir, f"_ablation_{os.path.basename(fpath)}")
    with open(tfile, "w") as f:
        f.write(stripped)
    try:
        r = subprocess.run([DAFNY, "verify", "--allow-warnings", tfile],
                          capture_output=True, text=True, timeout=60)
        return os.path.basename(fpath), r.returncode == 0
    except:
        return os.path.basename(fpath), False
    finally:
        try: os.remove(tfile)
        except: pass

def main():
    os.chdir(os.path.expanduser("~/miniF2F"))

    for split in ['test', 'valid']:
        with open(f"results/dafny/{split}/results.json") as f:
            results = json.load(f)

        verified = [r for r in results if r['status'] == 'verified']

        # Classify problems
        uses_defs, pure_arith = [], []
        uses_which = {}
        for r in verified:
            with open(r['id']) as f:
                content = f.read()
            used = get_used_defs(content)
            name = os.path.basename(r['id']).replace('.dfy', '')
            if used:
                uses_defs.append((name, sorted(used)))
                for u in used:
                    uses_which[u] = uses_which.get(u, 0) + 1
            else:
                pure_arith.append(r['id'])

        print(f"\n=== {split.upper()} ===")
        print(f"Baseline verified: {len(verified)}")
        print(f"Uses definitions.dfy: {len(uses_defs)}")
        print(f"Pure arithmetic: {len(pure_arith)}")

        # Verify pure arithmetic without includes
        still_pass = 0
        with ProcessPoolExecutor(max_workers=8) as ex:
            for name, ok in ex.map(verify_stripped, pure_arith):
                if ok:
                    still_pass += 1
        print(f"Still verify without includes: {still_pass}/{len(pure_arith)}")

        print(f"\nProblems using definitions.dfy:")
        for name, defs in sorted(uses_defs):
            print(f"  {name}: {', '.join(defs)}")

        print(f"\nDefinition usage counts:")
        for d, c in sorted(uses_which.items(), key=lambda x: -x[1]):
            print(f"  {d}: {c}")

if __name__ == "__main__":
    main()
