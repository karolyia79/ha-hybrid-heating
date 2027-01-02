# Security Policy / Biztonsági irányelv

## Supported Versions / Támogatott verziók

| Version / Verzió | Supported / Támogatott |
| :--- | :---: |
| `2.5.x` | ✅ Yes / Igen |
| `< 2.5.0` | ❌ No / Nem |

## Reporting a Vulnerability / Biztonsági hiba bejelentése

**EN:** Please **do not** open a public GitHub Issue for security vulnerabilities (such as WebSocket API authorization issues, XSS in the frontend panel, or credential handling bugs). Instead, use GitHub's **Private vulnerability reporting** under the repository's **Security → Advisories** tab.

**HU:** Biztonsági réseket (pl. WebSocket API jogosultsági hiba, frontend XSS vagy API-kulcs kezelési probléma) kérlek **ne** nyilvános Issue-ban jelents, hanem a repó **Security → Advisories → Report a vulnerability** privát űrlapján keresztül.

## Security Design Notes

- **100% Local Execution (`local_push`):** No cloud services are required.
- **API Keys & Secrets:** Any optional AI bridge API key (`ai_ml_api_key`) is masked in state responses and automatically stripped from JSON/ZIP configuration backups.
- **Physical Safety:** Software controls never replace mandatory mechanical heating/cooling safety devices (pressure relief valves, thermal discharge valves, overheat pipe thermostats).
