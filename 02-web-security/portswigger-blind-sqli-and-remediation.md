# PortSwigger Web Security Academy — SQL Injection, Blind Automation & Detection

**Category:** Web Application Security · **Target:** PortSwigger SQLi Labs (`WHERE`, `UNION`, Conditional Blind, Time-Based Blind)  
**Tools Used:** **Burp Suite Community** (Proxy & Repeater), **Python 3** (`requests`, `requests.Session`)

---

## 1. Attack Progression Covered

1. **`WHERE` Clause Bypass & `UNION` Exfiltration:**
   - Bypassed category filtering via `WHERE` injection to retrieve hidden items.
   - Determined column count (`ORDER BY` / `UNION SELECT NULL,...`), located string-compatible columns, and extracted credentials from `users`.
2. **Blind SQL Injection (Conditional Responses):**
   - When the query result isn't rendered, a single boolean UI change (`"Welcome back"`) acts as a 1-bit oracle.
   - Automated length discovery (`LENGTH(...)`) and character extraction (`SUBSTRING(...)`) in [`blind-sqli-conditional-extractor.py`](./blind-sqli-conditional-extractor.py).
3. **Blind SQL Injection (Time Delays & Binary Search):**
   - When neither data nor UI differences are returned, execution time becomes the side channel.
   - Because PostgreSQL `pg_sleep()` returns `void` (failing `AND pg_sleep(...)` with a type error), the payload is concatenated directly with `||` inside a `CASE WHEN` scalar subquery:
     ```sql
     '||(SELECT CASE WHEN ASCII(SUBSTRING(password, 1, 1)) > 79 THEN pg_sleep(0.2) ELSE pg_sleep(0) END FROM users WHERE username='administrator')--
     ```
   - Automated in [`blind-sqli-time-binary-search.py`](./blind-sqli-time-binary-search.py) using:
     - `requests.Session()` for HTTP keep-alive / TLS reuse so baseline latency stays low and consistent.
     - **Binary search** over printable ASCII (`32..126`), reducing ~62 linear guesses per character down to **7 requests per character**.

---

## 2. How to Fix (Remediation)

### Vulnerable Pattern (String Interpolation)
Never concatenate HTTP parameters, headers, or cookies (`TrackingId`) into SQL strings:

```python
# VULNERABLE: Attacker controls TrackingId cookie
query = f"SELECT TrackingId FROM TrackedUsers WHERE TrackingId = '{tracking_id}'"
cursor.execute(query)
```

### Secure Pattern (Parameterized Queries / Prepared Statements)
Bind user-controlled values as parameters so the database driver separates SQL structure from data:

```python
# SECURE: Parameterized query (psycopg2 / PostgreSQL)
query = "SELECT TrackingId FROM TrackedUsers WHERE TrackingId = %s"
cursor.execute(query, (tracking_id,))
```

**Defense-in-Depth:**
- **Least Privilege DB Accounts:** The web app's DB role should only have `SELECT`/`INSERT` on tables it actually needs—not unrestricted access to `users` or `pg_sleep()` if avoidable.
- **Query Timeouts:** Enforce strict statement timeouts (`statement_timeout` in PostgreSQL) on web-facing DB roles to limit time-based extraction and DoS.

---

## 3. How to Detect (Blue Team Telemetry)

Even when Blind SQLi returns `200 OK` on every request with no application errors, it leaves clear behavioral and database footprints:

| Telemetry Source | What to Look For |
| :--- | :--- |
| **Web Server / Reverse Proxy / WAF Logs** | • High-volume burst of `GET` requests from one IP/session to the same endpoint (e.g., 140–1,000+ requests to `/filter?category=...` in ~1–2 minutes).<br>• Uniform `200 OK` status codes paired with anomalous `Cookie` or `User-Agent` lengths/characters (`'`, `||`, `--`, `SELECT`, `CASE WHEN`, `SUBSTRING`, `ASCII`, `pg_sleep`).<br>• Consistent response-time bimodal distribution on the same URL (~100ms vs. fixed sleep spikes). |
| **Database Logs (PostgreSQL)** | • `log_min_duration_statement` firing on queries that normally execute in <5ms.<br>• Queries containing `pg_sleep`, `WAITFOR DELAY`, `SLEEP()`, or repeated `SUBSTRING`/`ASCII` probes against sensitive tables (`users`). |
