# SilverGuard Comprehensive Testing Framework

This directory contains the comprehensive testing framework for the SilverGuard phone automation system. The framework validates all core functionality including multi-platform automation, voice input processing, safety mechanisms, configuration management, and more.

## Quick Start

### Running All Tests

```bash
# Run all tests with default settings
python run_tests.py

# Run with verbose output and coverage
python run_tests.py --verbose --coverage

# Run tests in parallel for faster execution
python run_tests.py --parallel
```

### Running Specific Test Types

```bash
# Run only property-based tests
python run_tests.py --property

# Run only unit tests
python run_tests.py --unit

# Run only integration tests
python run_tests.py --integration
```

### Running Platform-Specific Tests

```bash
# Run Android-specific tests
python run_tests.py --android

# Run iOS-specific tests
python run_tests.py --ios

# Run HarmonyOS-specific tests
python run_tests.py --harmonyos
```

### Running Component-Specific Tests

```bash
# Run voice system tests
python run_tests.py --voice

# Run safety mechanism tests
python run_tests.py --safety

# Run configuration tests
python run_tests.py --config
```

## Framework Architecture

```
tests/
├── framework/              # Core testing framework
│   ├── manager.py         # Test execution coordination
│   └── generators.py      # Property test data generators
├── automation/            # Multi-platform automation tests
├── voice/                 # Voice input/output tests
├── safety/                # Safety mechanism tests
├── config/                # Configuration management tests
├── dialog/                # Dialog system tests
├── intent/                # Intent adapter tests
├── error/                 # Error handling tests
├── application/           # Application interface tests
├── integration/           # Cross-component integration tests
├── conftest.py           # Pytest configuration and fixtures
├── pytest.ini           # Pytest settings
└── README.md            # This file
```

## Test Types

### Property-Based Tests
- Use Hypothesis to generate random test data
- Run 100+ iterations per test by default
- Validate universal properties that should hold for all inputs
- Tagged with `@pytest.mark.property`

### Unit Tests
- Test individual components and functions
- Focus on specific examples and edge cases
- Validate error conditions and boundary cases
- Tagged with `@pytest.mark.unit`

### Integration Tests
- Test interactions between components
- Validate end-to-end workflows
- Test cross-platform compatibility
- Tagged with `@pytest.mark.integration`

## Configuration

### Environment Variables

```bash
# Test execution settings
export SILVERGUARD_TEST_MODE=true
export SILVERGUARD_TEST_ITERATIONS=100
export SILVERGUARD_TEST_TIMEOUT=300

# Mock settings
export SILVERGUARD_USE_MOCK_DEVICES=true
export SILVERGUARD_USE_MOCK_ASR=true

# Hypothesis settings
export HYPOTHESIS_MAX_EXAMPLES=100
export HYPOTHESIS_DEADLINE=30000
```

### Test Configuration

The `TestConfig` class allows customization of test execution:

```python
from tests.framework.manager import TestConfig

config = TestConfig(
    max_test_iterations=200,    # Property test iterations
    timeout_seconds=60,         # Test timeout
    test_android=True,          # Enable Android tests
    test_harmonyos=True,        # Enable HarmonyOS tests
    test_ios=True,              # Enable iOS tests
    use_mock_devices=True,      # Use mock devices
    use_mock_asr=False,         # Use real ASR providers
    generate_coverage_report=True
)
```

## Mock Services

The framework provides comprehensive mocking for:

### Device Interactions
- Mock device factory for all platforms
- Simulated screenshot capture
- Mock touch, swipe, and keyboard input
- Simulated app launching and navigation

### Voice Services
- Mock ASR engines for all providers
- Simulated speech recognition
- Mock TTS engines for voice output
- Dialect processing simulation

### AI Models
- Mock model client responses
- Simulated thinking processes
- Configurable action generation

## Fixtures

Common pytest fixtures available in all tests:

- `test_config`: Test configuration instance
- `test_manager`: Test framework manager
- `temp_dir`: Temporary directory for test data
- `mock_device_factory`: Mock device interactions
- `mock_asr_engine`: Mock speech recognition
- `mock_tts_engine`: Mock text-to-speech
- `mock_model_client`: Mock AI model client
- `sample_voice_commands`: Sample voice commands
- `sample_safety_scenarios`: Sample safety scenarios
- `sample_configurations`: Sample configurations

## Property Generators

The framework includes smart generators for domain-specific data:

```python
from tests.framework.generators import PropertyTestGenerator

# Generate device interactions
interactions = PropertyTestGenerator.device_interactions()

# Generate voice commands
commands = PropertyTestGenerator.voice_commands()

# Generate safety scenarios
scenarios = PropertyTestGenerator.safety_scenarios()

# Generate configuration data
configs = PropertyTestGenerator.configuration_data()
```

## Reports and Coverage

### HTML Reports
```bash
# Generate HTML test report
python run_tests.py --html-report

# View report
open tests/reports/report.html
```

### Coverage Reports
```bash
# Generate coverage report
python run_tests.py --coverage

# View HTML coverage report
open tests/reports/coverage_html/index.html
```

### XML Reports
```bash
# Generate JUnit XML for CI/CD
python run_tests.py --xml-report

# Output: tests/reports/junit.xml
```

## Continuous Integration

The framework is designed for CI/CD integration:

```yaml
# Example GitHub Actions workflow
- name: Run SilverGuard Tests
  run: |
    python run_tests.py --parallel --coverage --xml-report
    
- name: Upload Coverage
  uses: codecov/codecov-action@v3
  with:
    file: tests/reports/coverage.xml
```

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure project root is in Python path
2. **Mock Failures**: Check that mock fixtures are properly configured
3. **Timeout Issues**: Increase timeout for slow tests
4. **Coverage Issues**: Ensure all source files are included in coverage

### Debug Mode

```bash
# Run with debug logging
export TEST_DEBUG=true
python run_tests.py --verbose

# Check test execution log
cat tests/test_execution.log
```

### Performance Issues

```bash
# Run tests in parallel
python run_tests.py --parallel

# Reduce property test iterations
python run_tests.py --iterations 50

# Run specific test files only
python run_tests.py tests/test_specific.py
```

## Contributing

When adding new tests:

1. Follow the existing directory structure
2. Use appropriate pytest markers
3. Include both unit and property tests
4. Add fixtures for common test data
5. Update this README if adding new features

## Requirements

- Python 3.8+
- pytest 6.0+
- hypothesis 6.0+
- pytest-cov for coverage
- pytest-html for HTML reports
- pytest-xdist for parallel execution