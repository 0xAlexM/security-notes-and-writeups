# Ghidra Static Analysis Field Guide (Linux x86-64 ELF)

Hands-on reference for statically reversing compiled C/C++ binaries in **Ghidra**—covering initial binary triage, locating `main()` in stripped ELFs, cleaning up Decompiler output, recovering `struct` layouts, and inverting byte-level checks in Python.

---

## 1. The 5-Step Static Reversing Workflow

Whenever you face an unknown binary, run the same repeatable sequence:

1. **Terminal Triage (`file` & `strings`):**
   * `file target.elf` — Check architecture (`x86-64`), format (`ELF` vs. `PE32+`), linking (`dynamically` vs. `statically` linked), and whether symbols are **`not stripped`** or **`stripped`**.
   * `strings target.elf` — Check for plaintext flags, usage prompts (`"Usage: ..."`), or success/failure messages (`"Access Granted"`).
2. **Import & Analyze in Ghidra:**
   * Import into a Ghidra Project -> open in **CodeBrowser** -> click **Yes -> Analyze** with default analyzers enabled (includes the C++ **Demangler** for unstripped `_Z...` symbols).
3. **Anchor Into `main()`:**
   * Skip compiler boilerplate (`_init`, `_start`, `register_tm_clones`, `frame_dummy`) and jump straight to user code using one of the 3 anchors below.
4. **Iteratively Rename & Retype:**
   * Rename variables/functions (`L`), convert hex constants, recover `struct` pointers, and fix return types (`Ctrl+L`) so raw decompiler guesses collapse into clean C.
5. **Invert the Validation Logic:**
   * Work backward from the `"Access Granted"` branch using algebra or a short Python solver script.

---

## 2. Finding `main()` in Unstripped vs. Stripped Binaries

When compiled with `-s` (or `strip`), `.symtab` and `.strtab` are removed—wiping names like `main` and `verify_license` into generic `FUN_00101...` labels.

| Anchor | When to Use | Exact Steps in Ghidra |
| :--- | :--- | :--- |
| **1. Symbol Tree** | Unstripped binaries | Expand **Symbol Tree -> Functions** -> click **`main`**. |
| **2. `entry` -> `__libc_start_main`** | Stripped Linux ELFs *(fastest & most reliable)* | Click **`entry`** in **Functions**. In the Decompiler, inspect `__libc_start_main(FUN_00101..., ...)`. That **1st argument (`rdi`)** is always `main()`—double-click it and press **`L`** to rename it `main`. |
| **3. Defined Strings + `XREF`** | Stripped binaries with status output | Open **Window -> Defined Strings**, locate `"Access Granted"` or `"Usage:"`, double-click it, then double-click its **`XREF`** (*Cross-Reference*) in the Listing to jump straight into the function referencing it. |

---

## 3. Essential Ghidra Actions & UI Nuances

| Goal | Action / Shortcut | Practical Notes |
| :--- | :--- | :--- |
| **Rename variable / function / field** | Click identifier -> **`L`** | Updates every reference across both the Decompiler and Listing views. |
| **Retype variable or parameter** | Click variable -> **`Ctrl+L`** | Crucial for changing `undefined8` / `long` into `const char*`, `uint32_t`, or `bool`. |
| **Retype function return value** | Right-click return type -> **`Retype Return`** | Fixes `CONCAT71` / `CONCAT31` artifacts when a stripped function actually returns `bool`. |
| **Convert hex constant (`0x12dd`)** | Right-click constant -> **`Convert -> Unsigned Decimal`** | Make sure you click the **immediate operand** (`0x12dd`), not the left-hand RAM address or raw opcode bytes. Note: Ghidra hides `Signed Decimal` whenever a scalar is non-negative (`>= 0`), since `Unsigned Decimal` gives the exact same value. |
| **Export raw byte arrays to Python** | Highlight bytes in Listing -> Right-click -> **`Copy Special... -> Python List`** | Copies `.rodata` lookup tables/expected arrays directly as `[ 0x3d, 0x33, ... ]` with zero manual typing errors. |
| **Rebuild stripped C/C++ structs** | Right-click pointer param in Decompiler -> **`Auto Create Structure`** | Automatically creates a `struct` (including alignment padding gaps) and rewrites `*(uint *)(param_1 + 4)` into `param_1->field_0x4`. |

---

## 4. Decoding Common Decompiler Quirks & Compiler Optimizations

### A. Slaying `CONCAT71` and `CONCAT31`
In stripped binaries, you will frequently see expressions like:
```c
return CONCAT71((int7)((ulong)lVar1 >> 8), expected == actual);
```
* **Why it happens:** On `x86-64`, returning a 1-byte C++ `bool` sets **only `AL`** (`SETE AL`), leaving the upper 7 bytes of `RAX` untouched. Because symbols were stripped, Ghidra assumes the function returns a full 8-byte `undefined8` (`RAX`), so it literally glues (**`CONCAT`enates**) the **7** untouched upper bytes of `RAX` onto the **1** boolean byte in `AL` (`7` + `1` = `CONCAT71`; `3` + `1` on 32-bit `EAX` = `CONCAT31`).
* **2-Second Fix:** Right-click the function's `undefined8` return type -> **`Retype Return`** -> set it to **`bool`**. The entire `CONCAT71(...)` wrapper disappears immediately.

### B. Spotting `struct` Offsets & Alignment Padding
Before running **`Auto Create Structure`**, stripped `struct` pointers appear in the Decompiler as raw pointer arithmetic:
```c
// Before Auto Create Structure:
if (*param_1 == '\x03') {                    // offset +0 (uint8_t tier)
                                             // bytes +1..+3 skipped (3 bytes alignment padding!)
    tag = mix_serial(*(uint *)(param_1 + 4)); // offset +4 (uint32_t serial)
    return *(long *)(param_1 + 8) == ...;     // offset +8 (uint64_t checksum)
}
```
Running **`Auto Create Structure`** on `param_1` and renaming fields (`L`) restores clean `tok->tier`, `tok->serial`, and `tok->checksum` syntax.

### C. Compile-Time Constant Folding (`-O1` / `-O2`)
Optimizing compilers simplify pure algebraic checks before emitting machine instructions:
* **Folded Equation:** `int transformed = (pin * 3) + 7; return transformed == 14494;` is solved by `g++ -O1` at compile time into a single `CMP EDI, 0x12dd` (`pin == 4829`).
* **Preserved Runtime `LEA`:** Across non-inlined function boundaries (e.g., `return (x * 5) + 0x2A;`), `g++ -O1` emits a single `LEA EAX, [RDI + RDI*4 + 0x2a]` instruction.

---

## 5. Standard XOR Keygen / Solver Pattern (Python)

Real crackmes and malware rarely call `strcmp(input, "plaintext")` because `strings` exposes hardcoded passwords instantly. Instead, they validate transformed bytes against a `.rodata` array (`DAT_00102...`):

```c
// Decompiled check inside binary:
// (uint8_t)input[i] ^ (uint8_t)(0x5a + i) == DAT_00102060[i]
```

Because XOR is self-inverting ($a \oplus b = c \iff a = c \oplus b$), extract `DAT_00102060` via **`Copy Special... -> Python List`** and invert each byte:

```python
expected = [0x3d, 0x33, 0x6d, 0x39, 0x2c, 0x6b, 0x3f, 0x19, 0x5a, 0x55, 0x45, 0x44]

flag = "".join(chr(b ^ (0x5a + i)) for i, b in enumerate(expected))
print(flag)
```
