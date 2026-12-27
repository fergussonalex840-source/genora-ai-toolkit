# Contributing

Try the examples in the README and run:
`python -m unittest discover -s tests -v`.

Bug reports should include a synthetic input fixture, expected result,
actual result and Python version. Never include API keys, production logs or
customer data. Please keep changes small, deterministic, provider-independent
and covered by a regression test. Describe public CLI changes in the changelog.

## Initial roadmap

- Improve fixture validation and error diagnostics.
- Add a comparison command for evaluating two saved response sets.
- Explore machine-readable reporting and packaging after community feedback.

The maintainers welcome useful issues and pull requests; no response-time SLA.
