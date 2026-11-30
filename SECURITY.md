# Security policy

Open Exercise DB is a dataset plus a small offline toolchain (Python, no network access at runtime).

## Reporting

Please report security problems (malicious content in a contribution, vulnerable tooling, compromised
release artifacts) **privately** through GitHub: *Security → Report a vulnerability* on
<https://github.com/TheHackdes/open-exercise-db>. Do not open a public issue.

Maintainer: **TheHackdes**.

## Release integrity

Every release ships a `SHA256SUMS` file. Consumers should pin the checksum of the files they download:

```bash
sha256sum -c SHA256SUMS
```

## Not medical advice

The data is informational. It is not medical advice; exercise at your own risk.
