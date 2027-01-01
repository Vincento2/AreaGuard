# Running tests

AreaGuard uses the official `pytest-homeassistant` package to test the integration
with a real, simulated Home Assistant instance.

## Requirements

- Python 3.14.2 or newer.
- The test dependency version must match the Home Assistant version being tested.
- `habluetooth<10` is currently required because the matching
  `pytest-homeassistant` Bluetooth fixture still patches an API removed in
  `habluetooth 10`. This is a test-environment compatibility constraint only;
  it is not an AreaGuard runtime dependency.

## Install the test dependencies

Create and activate a virtual environment, then run:

```bash
python -m pip install -r requirements_test.txt
```

For another Home Assistant version, install the matching test package and retain
the Bluetooth compatibility constraint:

```bash
python -m pip install "pytest-homeassistant==2026.11.0" "habluetooth<10"
```

## Run the test suite

From the repository root:

```bash
python -m pytest
```

The GitHub Actions workflow runs the test suite against the minimum supported
Home Assistant version and the current tested version. Each job installs the
matching `pytest-homeassistant` release and the compatible Bluetooth test dependency.

## Test principles

- Test integration behavior through Home Assistant's public interfaces.
- Keep existing entity IDs, sensor values, attributes, and setup behavior covered
  by regression tests before refactoring.
- Add a regression test when fixing a reproducible bug.
- Keep unit tests for isolated, deterministic logic and use integration tests for
  config entries, entities, registries, notifications, and lifecycle behavior.
