# Contributing

1. `make install`
2. Write a failing test first. Parsing changes also need a sample layout in `tests/support/make_samples.py`.
3. `make check` must pass. Coverage has a 90% floor.
4. Run `make e2e` if you changed anything under `api/static`.

Keep invented data in samples. Never commit a real invoice.
