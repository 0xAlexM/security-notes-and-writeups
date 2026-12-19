# Security Notes, Write-Ups & Tooling

Hands-on technical write-ups, solver scripts, and Purple Team engineering notes covering reverse engineering, web application security, offensive enumeration, and detection engineering.

**Focus Areas:** Reverse Engineering (`x86-64`, Ghidra, GDB) · Web AppSec · Custom Security Tooling (`Python`, `C++`, `C#`) · Detection Engineering (`Sysmon`, `Wazuh`, Network Forensics)

---

## Repository Structure

| Directory | Contents |
| :--- | :--- |
| [`01-reverse-engineering/`](./01-reverse-engineering/) | `x86-64` assembly breakdowns, static/dynamic binary analysis in Ghidra & GDB, and Python keygen/solver scripts.<br>• [x86-64 C++ to Assembly Reference Guide (System V AMD64)](./01-reverse-engineering/x86-64-cpp-to-assembly-reference.md)<br>• [Ghidra Static Analysis Field Guide (Linux x86-64 ELF)](./01-reverse-engineering/ghidra-static-analysis-guide.md)<br>• [Write-Up: picoCTF / CyLab — `FactCheck` (C++ `std::string` Static + Dynamic Analysis)](./01-reverse-engineering/picoctf-factcheck-cpp-reversing.md)<br>• [Write-Up: picoCTF / CyLab — `Classic Crackme 0x100` (SWAR Popcount & Modular Inversion)](./01-reverse-engineering/picoctf-classic-crackme-0x100.md) · ([Python Solver](./01-reverse-engineering/classic-crackme-0x100-solver.py)) |
| [`02-web-security/`](./02-web-security/) | Web vulnerability mechanics, custom Python exploit scripts, secure code fixes, and server-log detection patterns.<br>• [PortSwigger — Blind SQL Injection, Automation & Detection](./02-web-security/portswigger-blind-sqli-and-remediation.md) · ([Conditional Extractor](./02-web-security/blind-sqli-conditional-extractor.py) · [Time-Based Binary Search](./02-web-security/blind-sqli-time-binary-search.py)) |
| [`03-red-team-and-tools/`](./03-red-team-and-tools/) | Retired lab machine write-ups, enumeration workflows, and standalone C++/Python recon utilities. |
| [`04-purple-team-and-detection/`](./04-purple-team-and-detection/) | Attack-and-detect lab cycles, PCAP/malware analysis write-ups, and custom SIEM/EDR detection rules. |

---

## Ethics & Write-Up Policy

* All testing, scripts, and research in this repository are performed strictly against **authorized lab environments**, **CTF challenges**, or **isolated local virtual machines**.
* Write-ups are **never** published for active machines or live CTF competitions—only for retired labs and challenges that permit public solutions.
