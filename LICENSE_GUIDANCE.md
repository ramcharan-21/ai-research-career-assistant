# License Selection Guidance

This repository is licensed under the **MIT License** ([`LICENSE`](LICENSE)), approved for public release by the repository owner.

## Recommended License Options

| License | Permissions | Copyleft | Patent Grant | Typical Fit |
| --- | --- | --- | --- | --- |
| **MIT License** (Recommended for portfolio) | Commercial use, modification, distribution, private use | No (permissive) | No explicit clause | Most widely adopted for developer portfolios and open-source FastAPI/React projects |
| **Apache License 2.0** | Commercial use, modification, distribution, private use | No (permissive) | Yes (explicit patent grant + retaliation clause) | Strong choice for enterprise-friendly AI/ML tooling and team collaboration |
| **GPL-3.0** | Requires derivative works distributed to remain open source under GPL-3.0 | Strong copyleft | Yes | Appropriate only if you want to require downstream forks to stay open source |

## Action Required Before Public Release

1. Confirm your chosen license (`MIT` or `Apache-2.0` is recommended for portfolio visibility).
2. Add the corresponding `LICENSE` file to the repository root before pushing to a public GitHub repository.
3. Verify compatibility with core third-party dependencies (`google-adk`, `chromadb`, `sentence-transformers`, `fastapi`, `react`, all of which use Apache-2.0 or MIT licenses).

