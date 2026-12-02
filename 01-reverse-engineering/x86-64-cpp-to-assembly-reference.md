# x86-64 C++ to Assembly Reference Guide (System V AMD64)

Practical field reference mapping C++ constructs (`if/else`, loops, arrays, pointers/references, `struct`/`class` layouts, and nested calls) to compiled **Linux x86-64 (Intel syntax)** assembly—built for static reversing in **Ghidra**, live debugging in **GDB**, and binary exploitation fundamentals.

---

## 1. Register Map & Calling Convention (Linux / System V AMD64)

Whenever a function begins on Linux `x86-64`, its first 6 integer/pointer arguments **always** arrive in the same registers from left to right:

| Role | 64-bit (`QWORD`) | 32-bit (`DWORD`) | 16-bit (`WORD`) | 8-bit (`BYTE`) | Survived Across `call`? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Return Value** | `rax` | `eax` | `ax` | `al` | No *(overwritten with return value)* |
| **1st Argument** *(or `this`)* | `rdi` | `edi` | `di` | `dil` | No *(Caller-Saved / Scratch)* |
| **2nd Argument** | `rsi` | `esi` | `si` | `sil` | No *(Caller-Saved / Scratch)* |
| **3rd Argument** | `rdx` | `edx` | `dx` | `dl` | No *(Caller-Saved / Scratch)* |
| **4th Argument** | `rcx` | `ecx` | `cx` | `cl` | No *(Caller-Saved / Scratch)* |
| **5th Argument** | `r8` | `r8d` | `r8w` | `r8b` | No *(Caller-Saved / Scratch)* |
| **6th Argument** | `r9` | `r9d` | `r9w` | `r9b` | No *(Caller-Saved / Scratch)* |
| **Safe Lockers (Callee-Saved)** | `rbx`, `rbp`, `r12`–`r15` | `ebx`, `ebp`, `r12d`–`r15d` | `bx`, `bp`, `r12w`–`r15w` | `bl`, `bpl`, `r12b`–`r15b` | **Yes!** *(Must be `push`ed/`pop`ped if borrowed)* |
| **Stack Pointer** | `rsp` | `esp` | `sp` | `spl` | **Yes** *(Points to top of stack)* |

* **Quick Parameter Order Trick:** **Di**ane's (`rdi`) **Si**lk (`rsi`) **D**ress (`rdx`) **C**osts (`rcx`) **$8** (`r8`) **9** (`r9`).
* **Implicit 32-to-64 Zero-Extension:** Writing to any 32-bit register (e.g., `mov eax, DWORD PTR [rdi]`) **automatically zeroes the upper 32 bits** of the 64-bit register (`rax`).

---

## 2. Memory Widths & C++ Type / Pointer Translation

### Assembly Size Specifiers
| Assembly Keyword | Size | Standard C++ Types | Fixed-Width Types (Ghidra-style) |
| :--- | :--- | :--- | :--- |
| `BYTE PTR` | **1 byte** (8 bits) | `char`, `bool`, `unsigned char` | `uint8_t`, `int8_t` |
| `WORD PTR` | **2 bytes** (16 bits) | `short`, `unsigned short` | `uint16_t`, `int16_t` |
| `DWORD PTR` | **4 bytes** (32 bits) | `int`, `unsigned int` | `uint32_t`, `int32_t` |
| `QWORD PTR` | **8 bytes** (64 bits) | `long long`, pointers (`T*`), references (`T&`) | `uint64_t`, `int64_t`, `size_t` |

### Pointers (`*` / `->`) vs. References (`&` / `.`)
Ghidra decompiles everything into C-style pointers, which generate the **exact same machine code** as C++ references:

```cpp
// C++ Reference Style               // C / Ghidra Pointer Style (Identical Assembly!)
bool check(Vault& v) {               bool check(const Vault* v) {
    return v.pin == 10;                  return v->pin == 10;
}                                    }

// Plain pointer dereference:
void add_five(int* x) { *x = (*x) + 5; }
```

---

## 3. Core Instructions, Math Idioms & Branching

### `mov` vs. `lea`
* **`mov eax, DWORD PTR [rdi + 8]`** — Goes into RAM at address `rdi + 8` and loads the 4-byte value stored there.
* **`lea eax, [rdi + rdi*2 + 5]`** (*Load Effective Address*) — Does **pure math** (`rdi * 3 + 5`) and puts the result into `eax` **without touching RAM**. Compilers love `lea` for fast multiplication/addition in a single instruction.

### Common Compiler Idioms & Comparisons
| Assembly Pattern | What It Actually Means in C++ |
| :--- | :--- |
| `xor eax, eax` | `eax = 0;` (`return 0;` or `return false;` — smaller & faster than `mov eax, 0`) |
| `test eax, eax` + `je .L1` | `if (eax == 0)` (`je` / `jz` = jump if zero) |
| `test al, 1` + `je .L1` | `if ((x & 1) == 0)` (checks whether lowest bit is `0` / even) |
| `cmp edi, 7` + `jne .L_fail` | Guard clause: `if (x != 7) goto fail;` (to survive, `x` **must equal `7`**!) |
| `cmp eax, edx` + `sete al` | `return (eax == edx);` (`sete` = Set if Equal `==`; `setne` = Set if Not Equal `!=`) |
| `jg` / `jge` / `jl` / `jle` | **Signed** comparisons (`>`, `>=`, `<`, `<=` on `int` / `int64_t`) |
| `ja` / `jae` / `jb` / `jbe` | **Unsigned** comparisons (`>`, `>=`, `<`, `<=` on `uint32_t` / `size_t` — *"above / below"*) |

---

## 4. Loops, Arrays & Scaled-Index Addressing

x86-64 can compute array indexing inside a single memory operand:
```text
[ base_ptr + index_reg * scale + constant_offset ]
```
Where `scale` can be **`1`, `2`, `4`, or `8`**—matching `sizeof(element)`:
* `BYTE PTR [rdi + rax]` → `char_arr[i]` (`scale = 1`)
* `DWORD PTR [rdi + rax*4]` → `int_arr[i]` (`scale = 4`, since each `int` is 4 bytes)
* `QWORD PTR [rdi + rax*8]` → `ll_arr[i]` (`scale = 8`, since each `long long` is 8 bytes)

**Recognizing a Loop:** Look for an index/counter register initialized to `0` (`xor eax, eax`), incremented each pass (`add rax, 1`), compared against a bound (`cmp rax, rsi`), with a **backward jump** (`jne .L_loop` or `jb .L_loop`) to an earlier label.

---

## 5. `struct` / `class` Memory Layouts & Alignment Padding

At the assembly level, `struct` and `class` variable names vanish completely into **`[base_reg + byte_offset]`**.

### The CPU Alignment Rule
A field of size **$N$ bytes** must start at a byte offset divisible by **$N$** (`uint32_t` needs `0, 4, 8, 12...`; `uint64_t` needs `0, 8, 16, 24...`).
* **Key Insight:** Empty padding gaps are **caused by whichever variable comes *next*** demanding an aligned slot—not by the small variable before it!

```cpp
struct PacketHeader {
    uint8_t  version;     // +0  (BYTE  [rdi])      -> takes byte 0
                          // bytes 1..7 = 7 bytes empty padding (caused by session_id needing multiple of 8!)
    uint64_t session_id;  // +8  (QWORD [rdi + 8])  -> takes bytes 8..15
    uint16_t flags;       // +16 (WORD  [rdi + 16]) -> takes bytes 16..17
                          // bytes 18..19 = 2 bytes empty padding (caused by checksum needing multiple of 4!)
    uint32_t checksum;    // +20 (DWORD [rdi + 20]) -> takes bytes 20..23
};                        // Total sizeof = 24 bytes (reordering largest-to-smallest shrinks this to 16 bytes!)
```

### Security Takeaways (Red + Blue)
* **Blue Team / Malware RE:** Spotting repeated fixed offsets off the same pointer (`[rdi]`, `[rdi + 8]`, `[rdi + 16]`, `[rdi + 20]`) tells you `rdi` points to a `struct`/`class` and reveals every field's exact byte size.
* **Red Team (Uninitialized Padding Leaks):** Setting `hdr.version = ...` on a stack-allocated struct does **not** zero out the 9 hidden padding bytes—sending `sizeof(hdr)` over a socket without `= {}` or `memset` leaks leftover stack pointers/canaries (classic ASLR info-leak bug).

---

## 6. Nested `call` / `ret` Frames & Stripped-Binary Reversing

### What `call` and `ret` Do on the Stack
* **`call sub_401100`** — Pushes the 8-byte **return address** (address of the next instruction) onto the stack (`rsp -= 8`), then jumps to `sub_401100`.
* **`ret`** — Pops the 8-byte address currently at `[rsp]` into `rip` (`rsp += 8`), returning to the caller.
* **Red Team Connection:** Stack buffer overflows corrupt that saved return address on the stack so `ret` jumps to attacker-controlled code.

### `-O0` vs. `-O1` / `-O2`
* **`-O0` (Unoptimized / Debug):** Copies incoming parameters onto stack frame boxes (`[rbp - 4]`, `[rbp - 8]`) right at the start of the function.
* **`-O1` / `-O2` (Release / Real-World Binaries):** Keeps variables directly in registers. Any value needed *after* a `call` (like a `struct*` originally in `rdi`, or a 2nd argument in `esi`) is stashed into a **Callee-Saved "Safe Locker"** (`rbx`, `rbp`, `r12`–`r15`) beforehand so the helper function can't wipe it out.

### Worked Example: Reversing a Stripped Binary (`sub_` = Subroutine)

**Raw Stripped Assembly:**
```nasm
sub_401100:
    lea     eax, [rdi + rdi]         ; eax = arg1 * 2
    add     eax, 10                  ; eax = (arg1 * 2) + 10
    ret

sub_401140:
    push    rbx                      ; save old rbx on stack
    mov     rbx, rdi                 ; stash struct pointer (rdi) in safe locker rbx!
    cmp     BYTE PTR [rdi], 7        ; check field1 (uint8_t at +0) == 7
    jne     .L_fail
    mov     edi, DWORD PTR [rdi + 4] ; pass field2 (uint32_t at +4, after 3 pad bytes) as arg1
    call    sub_401100
    cmp     eax, 30                  ; helper(field2) must equal 30 -> field2 = 10
    jne     .L_fail
    mov     edx, DWORD PTR [rbx + 4] ; edx = field2 (using saved pointer in rbx!)
    add     edx, eax                 ; edx = field2 + 30
    cmp     QWORD PTR [rbx + 8], rdx ; check field3 (uint64_t at +8) == field2 + 30
    sete    al                       ; return true (1) if equal
    pop     rbx
    ret

.L_fail:
    xor     eax, eax                 ; return false (0)
    pop     rbx
    ret
```

**Reconstructed C++ & Valid Input (`{7, 10, 40}`):**
```cpp
#include <cstdint>

struct VaultAuth {
    uint8_t  tier;   // +0 (1 byte + 3 bytes alignment padding)
    uint32_t pin;    // +4 (4 bytes)
    uint64_t token;  // +8 (8 bytes)
};

uint32_t compute_tag(uint32_t x) {
    return (x * 2) + 10;
}

bool verify_vault(const VaultAuth* v) {
    if (v->tier != 7) return false;
    uint32_t res = compute_tag(v->pin);
    if (res != 30) return false;
    return v->token == (v->pin + res);
}
// Winning struct values: tier = 7, pin = 10, token = 40
```
