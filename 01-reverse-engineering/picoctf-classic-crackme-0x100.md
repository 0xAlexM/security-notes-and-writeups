# picoCTF / CyLab — `Classic Crackme 0x100` (SWAR Popcount & Modular Inversion)

**Category:** Reverse Engineering · **Difficulty:** Medium · **Target:** `x86-64` Linux ELF  
**Tools Used:** **Ghidra** (Static Decompilation), **Python 3** (Keygen / Inversion Script)

---

## 1. Challenge Overview

`Classic Crackme 0x100` prompts the user for a password, transforms the input character by character, and compares the result against a hardcoded 50-character lowercase target string:

```text
zpwyduihqzxrxbkdapjnnoftgyocsqrxyxqrhaqxywoespqfit
```

Rather than brute-forcing or reaching immediately for a constraint solver like `z3`, static analysis in **Ghidra** shows that the transformation is a pure per-index Caesar cipher that can be inverted directly in Python.

---

## 2. Static Analysis in Ghidra

Decompiling the checking routine reveals two parts inside a loop over each index `j` of the input string:

### Part A: Per-Index Shift Calculation (SWAR Popcount)
For each character index `j`, the binary computes a `shift` value using bitmasks `85` (`0x55`), `51` (`0x33`), and `15` (`0x0f`):

```c
uvar2 = (((j % 255) >> 1) & 0x55) + ((j % 255) & 0x55);
uvar2 = ((uvar2 >> 2) & 0x33) + (uvar2 & 0x33);
shift = (uvar2 >> 4) + (uvar2 & 0x0f);
```

This is the classic **SWAR (SIMD Within A Register)** parallel bit-count (Hamming weight / `popcount`) algorithm on an 8-bit value (`j % 255`):
1. **`0x55` (`01010101₂`):** Sums adjacent 1-bit pairs into 2-bit counts.
2. **`0x33` (`00110011₂`):** Sums adjacent 2-bit counts into 4-bit nibble counts.
3. **`0x0f` (`00001111₂`):** Sums the two 4-bit nibbles into the final count of set bits.

### Part B: 3-Round Modular Shift
Once `shift` is computed for index `j`, the character (normalized to `0..25` via `- 'a'`) is shifted forward by `shift` modulo `26` across **3 passes**, then mapped back to `'a'..'z'`.

---

## 3. Inverting the Transform in Python

Because `shift` depends **only** on the index `j` and not on any secret input bytes, every character position is an independent bijection over `'a'..'z'`. Inverting it only requires subtracting `shift` three times modulo `26`:

```python
val = ord(ch) - ord("a")
for _ in range(3):
    val = (val - shift) % 26
```

Full solver script: [`classic-crackme-0x100-solver.py`](./classic-crackme-0x100-solver.py).

Feeding the recovered 50-character string back into the challenge binary passes the check and outputs the flag.

---

## 4. Key Takeaways

* **Recognize Bit-Twiddling Idioms:** Seeing `0x55`, `0x33`, and `0x0f` with shifts of `1`, `2`, and `4` in a decompiler almost always indicates an 8-bit SWAR `popcount`. Recognizing the pattern saves time compared to tracing every bitmask by hand.
* **Check Invertibility Before Using `z3`:** Constraint solvers are great for multi-variable equations, but when a transform is a per-index bijection, a 15-line Python inversion script is faster and cleaner.
