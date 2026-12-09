# picoCTF / CyLab — `FactCheck` (C++ `std::string` Static + Dynamic Analysis)

**Category:** Reverse Engineering · **Difficulty:** Medium · **Target:** `x86-64` Linux ELF (`PIE`, dynamically linked, C++ `libstdc++`, not stripped)  
**Tools Used:** `file`, **Ghidra** (Static Decompilation & Assembly Inspection), **GDB** (Runtime Breakpoints & Stack Memory Inspection)

---

## 1. Initial Triage & Execution Behavior

Running `file` on the challenge binary (`bin`) shows a standard 64-bit Position-Independent Executable (`PIE`) compiled from C++ with symbols intact. However, executing `./bin` inside an isolated Linux workspace produces **zero console output** and exits immediately with status `0`.

Opening `main()` in **Ghidra** immediately explains why: there are no calls to `printf`, `puts`, or `std::cout` anywhere in the function.

---

## 2. Static Analysis in Ghidra (`std::__cxx11::string` Lifecycle)

Decompiling `main()` reveals three distinct phases driven by C++ RAII (`std::__cxx11::string`):

1. **String Construction (Top of `main`):**
   * Initializes an accumulator string (`local_248`) containing the flag prefix, followed by 16 single-character `std::string` objects (`local_228` down to `local_48`):
     ```cpp
     std::__cxx11::string::string<>(local_248, "academy{REDACTED_", &local_2d1);
     ```
2. **Conditional Appends (Middle of `main`):**
   * Evaluates a series of character comparisons (`std::__cxx11::string::operator[]`) and conditionally appends selected character objects onto `local_248` via `operator+=`, finishing with the closing brace:
     ```cpp
     std::__cxx11::string::operator+=(local_248, local_1a8);
     std::__cxx11::string::operator+=(local_248, local_88);
     std::__cxx11::string::operator+=(local_248, local_228);
     std::__cxx11::string::operator+=(local_248, local_128);
     std::__cxx11::string::operator+=(local_248, '}');
     ```
3. **Automatic Scope Destruction (Bottom of `main`):**
   * Immediately after appending `'}'`, the compiler emits destructors (`~string`) for every local string in reverse construction order before returning `0`:
     ```cpp
     std::__cxx11::string::~string(local_48);   // Ghidra address: 0x00101955 (offset 0x1955)
     std::__cxx11::string::~string(local_68);
     // ...
     std::__cxx11::string::~string(local_248);
     ```

Because the binary computes the entire string in memory and only wipes it when the destructors run at the end of `main()`, we do not need to evaluate every `if` branch manually. Instead, we can pause execution in **GDB** at offset `0x1955`—right *after* `operator+=(local_248, '}')` completes and right *before* `~string` destroys `local_248`.

![Ghidra Listing and Decompiler view showing final operator+= calls, RBP - 0x240 displacement, and ~string destructors starting at 0x00101955](./images/factcheck-ghidra-destructor-offset.png)

---

## 3. Dynamic Extraction in GDB

### Step 1: Resolve the Live PIE Base Address
Ghidra loads `PIE` binaries at a static default base of `0x00100000`, so instruction `0x00101955` sits at file/virtual offset **`0x1955`**.

Inside the container environment, OS address randomization remains active (`warning: Error disabling address space randomization: Operation not permitted`), meaning a fresh base address is assigned on each run. Using `start` pauses execution at the entry of `main()` after the loader maps the binary into RAM:

```text
(gdb) start
Temporary breakpoint 1, 0x00005ed822d07359 in main ()

(gdb) info proc mappings
Mapped address spaces:
          Start Addr           End Addr       Size     Offset  Perms  objfile
      0x5ed822d06000     0x5ed822d07000     0x1000        0x0  r--p   /home/user/saved_files/re/bin
      0x5ed822d07000     0x5ed822d08000     0x1000     0x1000  r-xp   /home/user/saved_files/re/bin
```

The lowest mapped segment for `bin` begins at **`0x5ed822d06000`**.

### Step 2: Set the `Base + Offset` Breakpoint
Letting GDB evaluate `Base + Offset` directly avoids manual hex-addition typos (such as concatenating digits instead of adding place values `0x...6000 + 0x1955 = 0x...7955`):

```text
(gdb) b *(0x5ed822d06000 + 0x1955)
Breakpoint 2 at 0x5ed822d07955
(gdb) c
Continuing.

Breakpoint 2, 0x00005ed822d07955 in main ()
```

### Step 3: Account for Ghidra's `local_X` Frame Offset & GCC `std::string` ABI
Two low-level details matter when reading `local_248` in GDB:

1. **Ghidra `CFA` Naming vs. `RBP`:** Ghidra names stack variables (`local_248`) relative to the Canonical Frame Address (`RSP` upon function entry, *before* the 8-byte `PUSH RBP`). Checking the `LEA` instruction that loads `RDI` for `operator+=(local_248, '}')` in Ghidra's assembly listing confirms the actual frame-pointer offset is **`[RBP - 0x240]`** (`0x248 - 0x8`).
2. **GCC `libstdc++` `std::__cxx11::basic_string` Layout:** On 64-bit Linux, a `std::string` object occupies 32 bytes on the stack, and its very first 8-byte field (`_M_p` at offset `+0x0`) is always a `char *` pointer to the underlying null-terminated character buffer (pointing either to the inline 16-byte Short String Optimization buffer or to a heap allocation once length exceeds 15 bytes).

Dereferencing `$rbp - 0x240` as a `char **` at Breakpoint 2 reveals the completed string cleanly:

```text
(gdb) p *(char **)($rbp - 0x240)
$1 = 0x5ed84a912eb0 "academy{REDACTED}"
```

---

## 4. Key Takeaways

* **Hybrid Static + Dynamic Reversing Saves Time:** Static analysis in Ghidra quickly revealed *where* the final buffer lived and *when* it finished assembling (`0x1955`), while GDB executed all the branch logic automatically in a fraction of a second. This same pattern applies directly to malware analysis when extracting runtime-decrypted C2 strings or configurations in an isolated VM before cleanup routines wipe them.
* **Never Guess `RBP` Offsets from Ghidra Variable Names:** Because `PUSH RBP` shifts the stack by 8 bytes at function entry, always verify the exact `[RBP - 0x...]` displacement in Ghidra's assembly listing (`LEA`) before inspecting stack slots in GDB.
* **Let GDB Compute `Base + Offset`:** Under active ASLR/PIE, `b *(0x<base> + 0x<offset>)` prevents place-value mistakes when translating static decompiler offsets into live memory addresses.
