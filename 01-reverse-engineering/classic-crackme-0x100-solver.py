"""Solver for picoCTF / CyLab 'Classic Crackme 0x100'.

Inverts the per-index SWAR popcount shift applied across 3 forward rounds
mod 26 on lowercase ASCII characters ('a'-'z').
"""


def swar_popcount_u8(value: int) -> int:
    """Compute the 8-bit Hamming weight (popcount) using SWAR bit-twiddling."""
    v = value % 255
    v = ((v >> 1) & 0x55) + (v & 0x55)
    v = ((v >> 2) & 0x33) + (v & 0x33)
    return (v >> 4) + (v & 0x0F)


def invert_crackme(target: str, rounds: int = 3) -> str:
    """Recover the expected input string from the transformed target string."""
    recovered = []
    for idx, ch in enumerate(target):
        shift = swar_popcount_u8(idx)
        val = ord(ch) - ord("a")
        for _ in range(rounds):
            val = (val - shift) % 26
        recovered.append(chr(val + ord("a")))
    return "".join(recovered)


if __name__ == "__main__":
    TARGET = "zpwyduihqzxrxbkdapjnnoftgyocsqrxyxqrhaqxywoespqfit"
    print(invert_crackme(TARGET))
