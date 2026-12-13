# Security

## What the service does with files

- Files are read in memory or in a temporary folder with a fixed name, then deleted. Nothing is stored.
- The file type is decided from the first bytes. The upload name is only displayed, never used as a path.
- Limits apply to file size, files per request, pages per scan and OCR time per page.
- Responses carry a strict Content-Security-Policy, `nosniff`, a no-referrer policy and `no-store` on API calls.
- Spreadsheet cells that start with `=`, `+`, `-` or `@` are prefixed with a quote so they cannot run as formulas.
- The container runs as a non-root user with a read-only filesystem and no extra capabilities.

## Not included

There is no login. Run it on a private network or behind your own authentication.

## Reporting a problem

Open a private security advisory at <https://github.com/sai-charan1/invoice-reader/security/advisories/new>, or email saicharansripada5@gmail.com. Please do not post files containing real customer data.
