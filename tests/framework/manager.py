"""
Test Framework Manager for coordinating comprehensive SilverGuard testing.

This module provides the TestFrameworkManager class that coordinates test execution
across all components, manages test data generation and cleanup, provides unified
reporting and logging, and handles test environment setup and teardown.
"""

import logging
import os
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Type, Union
import unittest
from hypothesis import settings, Verbosity

logger = logging.getLogger(__name__)


@dataclass
class TestConfig:
    """Configuration for test execution."""
    
    # Test execution settings
    max_test_iterations: int = 100
    timeout_seconds: int = 30
    parallel_execution: bool = True
    
    # Platform settings
    test_android: bool = True
    test_harmonyos: bool = True
    test_ios: bool = True
    
    # Voice testing settings
    test_voice_providers: List[str] = field(default_factory=lambda: ["aliyun", "baidu"])
    test_dialects: List[str] = field(default_factory=lambda: ["mandarin", "cantonese"])
    
    # Safety testing settings
    test_safety_scenarios: bool = True
    test_fraud_patterns: bool = True
    
    # Mock settings
    use_mock_devices: bool = True
    use_mock_asr: bool = False
    
    # Reporting settings
    generate_coverage_report: bool = True
    export_test_data: bool = False


@dataclass
class TestResult:
    """Result of a test execution."""
    
    test_name: str
    test_type: str  # "property", "unit", "integration"
    success: bool
    execution_time_ms: float
    
    # Property test specific
    iterations_run: int = 0
    counterexample: Optional[Any] = None
    
    # Error information
    error_message: Optional[str] = None
    stack_trace: Optional[str] = None
    
    # Metrics
    coverage_percentage: float = 0.0
    performance_metrics: Dict[str, float] = field(default_factory=dict)


class TestFrameworkManager:
    """
    Coordinates test execution across all SilverGuard components.
    
    This class manages the overall testing process including:
    - Test discovery and execution coordination
    - Test environment setup and teardown
    - Result collection and reporting
    - Resource management and cleanup
    """
    
    def __init__(self, config: Optional[TestConfig] = None):
        """
        Initialize the test framework manager.
        
        Args:
            config: Test configuration. If None, uses default configuration.
        """
        self.config = config or TestConfig()
        self.test_results: List[TestResult] = []
        self.temp_dir: Optional[str] = None
        self.start_time: Optional[float] = None
        
        # Configure Hypothesis for property-based testing
        settings.register_profile("silverguard", 
            max_examples=self.config.max_test_iterations,
            verbosity=Verbosity.verbose,
            deadline=self.config.timeout_seconds * 1000,  # Convert to milliseconds
            suppress_health_check=[],
        )
        settings.load_profile("silverguard")
        
        # Set up logging
        self._setup_logging()
    
    def _setup_logging(self) -> None:
        """Configure logging for test execution."""
        log_level = logging.DEBUG if os.getenv("TEST_DEBUG") else logging.INFO
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler('tests/test_execution.log')
            ]
        )
    
    def setup_test_environment(self) -> None:
        """Set up the test environment including temporary directories and mock services."""
        logger.info("Setting up test environment...")
        
        # Create temporary directory for test data
        self.temp_dir = tempfile.mkdtemp(prefix="silverguard_test_")
        logger.info(f"Created temporary directory: {self.temp_dir}")
        
        # Set environment variables for testing
        os.environ["SILVERGUARD_TEST_MODE"] = "true"
        os.environ["SILVERGUARD_TEST_TEMP_DIR"] = self.temp_dir
        
        if self.config.use_mock_devices:
            os.environ["SILVERGUARD_USE_MOCK_DEVICES"] = "true"
        
        if self.config.use_mock_asr:
            os.environ["SILVERGUARD_USE_MOCK_ASR"] = "true"
        
        self.start_time = time.time()
        logger.info("Test environment setup complete")
    
    def teardown_test_environment(self) -> None:
        """Clean up the test environment and temporary resources."""
        logger.info("Tearing down test environment...")
        
        # Clean up temporary directory
        if self.temp_dir and os.path.exists(self.temp_dir):
            import shutil
            shutil.rmtree(self.temp_dir, ignore_errors=True)
            logger.info(f"Cleaned up temporary directory: {self.temp_dir}")
        
        # Clean up environment variables
        test_env_vars = [
            "SILVERGUARD_TEST_MODE",
            "SILVERGUARD_TEST_TEMP_DIR", 
            "SILVERGUARD_USE_MOCK_DEVICES",
            "SILVERGUARD_USE_MOCK_ASR"
        ]
        
        for var in test_env_vars:
            if var in os.environ:
                del os.environ[var]
        
        logger.info("Test environment teardown complete")
    
    def discover_tests(self, test_directory: str = "tests") -> List[unittest.TestCase]:
        """
        Discover all test cases in the specified directory.
        
        Args:
            test_directory: Directory to search for tests.
            
        Returns:
            List of discovered test cases.
        """
        logger.info(f"Discovering tests in {test_directory}...")
        
        loader = unittest.TestLoader()
        suite = loader.discover(test_directory, pattern="test_*.py")
        
        test_cases = []
        for test_group in suite:
            for test_case in test_group:
                if hasattr(test_case, '_tests'):
                    test_cases.extend(test_case._tests)
                else:
                    test_cases.append(test_case)
        
        logger.info(f"Discovered {len(test_cases)} test cases")
        return test_cases
    
    def run_test_suite(self, test_directory: str = "tests") -> Dict[str, Any]:
        """
        Run the complete test suite and return results.
        
        Args:
            test_directory: Directory containing tests to run.
            
        Returns:
            Dictionary containing test execution results and metrics.
        """
        logger.info("Starting comprehensive test suite execution...")
        
        try:
            # Set up test environment
            self.setup_test_environment()
            
            # Discover and run tests
            test_cases = self.discover_tests(test_directory)
            
            # Run tests with unittest runner
            runner = unittest.TextTestRunner(
                verbosity=2,
                stream=open('tests/test_output.log', 'w'),
                buffer=True
            )
            
            suite = unittest.TestSuite(test_cases)
            result = runner.run(suite)
            
            # Collect results
            execution_time = time.time() - (self.start_time or time.time())
            
            summary = {
                "total_tests": result.testsRun,
                "failures": len(result.failures),
                "errors": len(result.errors),
                "skipped": len(result.skipped) if hasattr(result, 'skipped') else 0,
                "success_rate": (result.testsRun - len(result.failures) - len(result.errors)) / max(result.testsRun, 1),
                "execution_time_seconds": execution_time,
                "test_results": self.test_results
            }
            
            logger.info(f"Test suite completed: {summary['total_tests']} tests, "
                       f"{summary['success_rate']:.2%} success rate")
            
            return summary
            
        except Exception as e:
            logger.error(f"Test suite execution failed: {e}")
            raise
        finally:
            # Always clean up
            self.teardown_test_environment()
    
    def add_test_result(self, result: TestResult) -> None:
        """
        Add a test result to the collection.
        
        Args:
            result: TestResult instance to add.
        """
        self.test_results.append(result)
        logger.debug(f"Added test result: {result.test_name} - {'PASS' if result.success else 'FAIL'}")
    
    def generate_report(self, output_file: str = "tests/test_report.html") -> None:
        """
        Generate a comprehensive test report.
        
        Args:
            output_file: Path to output the HTML report.
        """
        logger.info(f"Generating test report: {output_file}")
        
        # Create basic HTML report
        html_content = self._generate_html_report()
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"Test report generated: {output_file}")
    
    def _generate_html_report(self) -> str:
        """Generate HTML content for the test report."""
        total_tests = len(self.test_results)
        passed_tests = sum(1 for r in self.test_results if r.success)
        failed_tests = total_tests - passed_tests
        success_rate = (passed_tests / max(total_tests, 1)) * 100
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>SilverGuard Test Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .summary {{ background: #f5f5f5; padding: 15px; border-radius: 5px; }}
                .pass {{ color: green; }}
                .fail {{ color: red; }}
                table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
            </style>
        </head>
        <body>
            <h1>SilverGuard Comprehensive Test Report</h1>
            
            <div class="summary">
                <h2>Test Summary</h2>
                <p><strong>Total Tests:</strong> {total_tests}</p>
                <p><strong>Passed:</strong> <span class="pass">{passed_tests}</span></p>
                <p><strong>Failed:</strong> <span class="fail">{failed_tests}</span></p>
                <p><strong>Success Rate:</strong> {success_rate:.1f}%</p>
            </div>
            
            <h2>Test Results</h2>
            <table>
                <tr>
                    <th>Test Name</th>
                    <th>Type</th>
                    <th>Status</th>
                    <th>Execution Time (ms)</th>
                    <th>Iterations</th>
                </tr>
        """
        
        for result in self.test_results:
            status_class = "pass" if result.success else "fail"
            status_text = "PASS" if result.success else "FAIL"
            
            html += f"""
                <tr>
                    <td>{result.test_name}</td>
                    <td>{result.test_type}</td>
                    <td class="{status_class}">{status_text}</td>
                    <td>{result.execution_time_ms:.1f}</td>
                    <td>{result.iterations_run}</td>
                </tr>
            """
        
        html += """
            </table>
        </body>
        </html>
        """
        
        return html


# Global test framework manager instance
_test_manager: Optional[TestFrameworkManager] = None


def get_test_manager(config: Optional[TestConfig] = None) -> TestFrameworkManager:
    """
    Get the global test framework manager instance.
    
    Args:
        config: Optional test configuration for initialization.
        
    Returns:
        TestFrameworkManager instance.
    """
    global _test_manager
    if _test_manager is None:
        _test_manager = TestFrameworkManager(config)
    return _test_manager


def reset_test_manager() -> None:
    """Reset the global test framework manager instance."""
    global _test_manager
    if _test_manager:
        _test_manager.teardown_test_environment()
    _test_manager = None