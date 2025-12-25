#!/usr/bin/env python3
"""
Test runner script for SilverGuard comprehensive testing.

This script provides a convenient way to run the complete test suite
with proper configuration and reporting.

Usage:
    python run_tests.py [options]

Examples:
    # Run all tests
    python run_tests.py
    
    # Run only property tests
    python run_tests.py --property
    
    # Run tests for specific platform
    python run_tests.py --android
    
    # Run with coverage report
    python run_tests.py --coverage
    
    # Run in verbose mode
    python run_tests.py --verbose
"""

import argparse
import os
import sys
import subprocess
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from tests.framework.manager import TestFrameworkManager, TestConfig


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="SilverGuard Comprehensive Test Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Run all tests
    python run_tests.py
    
    # Run only property tests  
    python run_tests.py --property
    
    # Run tests for specific platform
    python run_tests.py --android
    
    # Run with detailed coverage
    python run_tests.py --coverage --verbose
    
    # Run specific test file
    python run_tests.py tests/test_automation.py
        """
    )
    
    # Test selection options
    parser.add_argument(
        "--property", action="store_true",
        help="Run only property-based tests"
    )
    parser.add_argument(
        "--unit", action="store_true", 
        help="Run only unit tests"
    )
    parser.add_argument(
        "--integration", action="store_true",
        help="Run only integration tests"
    )
    
    # Platform selection
    parser.add_argument(
        "--android", action="store_true",
        help="Run only Android-specific tests"
    )
    parser.add_argument(
        "--ios", action="store_true",
        help="Run only iOS-specific tests"
    )
    parser.add_argument(
        "--harmonyos", action="store_true",
        help="Run only HarmonyOS-specific tests"
    )
    
    # Component selection
    parser.add_argument(
        "--voice", action="store_true",
        help="Run only voice-related tests"
    )
    parser.add_argument(
        "--safety", action="store_true",
        help="Run only safety mechanism tests"
    )
    parser.add_argument(
        "--config", action="store_true",
        help="Run only configuration tests"
    )
    
    # Execution options
    parser.add_argument(
        "--coverage", action="store_true",
        help="Generate detailed coverage report"
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--parallel", "-p", action="store_true",
        help="Run tests in parallel"
    )
    parser.add_argument(
        "--iterations", type=int, default=100,
        help="Number of iterations for property tests (default: 100)"
    )
    parser.add_argument(
        "--timeout", type=int, default=300,
        help="Test timeout in seconds (default: 300)"
    )
    
    # Output options
    parser.add_argument(
        "--html-report", action="store_true",
        help="Generate HTML test report"
    )
    parser.add_argument(
        "--xml-report", action="store_true", 
        help="Generate XML test report"
    )
    parser.add_argument(
        "--output-dir", default="tests/reports",
        help="Output directory for reports (default: tests/reports)"
    )
    
    # Test files
    parser.add_argument(
        "test_files", nargs="*",
        help="Specific test files to run"
    )
    
    return parser.parse_args()


def build_pytest_command(args):
    """Build pytest command based on arguments."""
    cmd = ["python", "-m", "pytest"]
    
    # Add verbosity
    if args.verbose:
        cmd.extend(["-v", "-s"])
    
    # Add parallel execution
    if args.parallel:
        cmd.extend(["-n", "auto"])
    
    # Add timeout (only if pytest-timeout is available)
    try:
        import pytest_timeout
        cmd.extend(["--timeout", str(args.timeout)])
    except ImportError:
        # pytest-timeout not available, skip timeout option
        pass
    
    # Add coverage options
    if args.coverage:
        cmd.extend([
            "--cov=silver_agent",
            "--cov=phone_agent", 
            f"--cov-report=html:{args.output_dir}/coverage_html",
            f"--cov-report=xml:{args.output_dir}/coverage.xml",
            "--cov-report=term-missing",
            "--cov-fail-under=80"
        ])
    
    # Add report options
    if args.html_report:
        cmd.extend([f"--html={args.output_dir}/report.html", "--self-contained-html"])
    
    if args.xml_report:
        cmd.extend([f"--junitxml={args.output_dir}/junit.xml"])
    
    # Add marker filters
    markers = []
    if args.property:
        markers.append("property")
    if args.unit:
        markers.append("unit")
    if args.integration:
        markers.append("integration")
    if args.android:
        markers.append("android")
    if args.ios:
        markers.append("ios")
    if args.harmonyos:
        markers.append("harmonyos")
    if args.voice:
        markers.append("voice")
    if args.safety:
        markers.append("safety")
    if args.config:
        markers.append("config")
    
    if markers:
        cmd.extend(["-m", " or ".join(markers)])
    
    # Add test files or default test directory
    if args.test_files:
        cmd.extend(args.test_files)
    else:
        cmd.append("tests/")
    
    return cmd


def setup_test_environment(args):
    """Set up test environment and configuration."""
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Set environment variables for testing
    os.environ["SILVERGUARD_TEST_MODE"] = "true"
    os.environ["SILVERGUARD_TEST_ITERATIONS"] = str(args.iterations)
    os.environ["SILVERGUARD_TEST_TIMEOUT"] = str(args.timeout)
    
    # Configure Hypothesis settings
    os.environ["HYPOTHESIS_MAX_EXAMPLES"] = str(args.iterations)
    os.environ["HYPOTHESIS_DEADLINE"] = str(args.timeout * 1000)  # Convert to ms
    
    print(f"🔧 Test environment configured:")
    print(f"   - Iterations: {args.iterations}")
    print(f"   - Timeout: {args.timeout}s")
    print(f"   - Output directory: {args.output_dir}")
    print(f"   - Parallel execution: {args.parallel}")
    print()


def main():
    """Main test runner function."""
    args = parse_args()
    
    print("🚀 SilverGuard Comprehensive Test Runner")
    print("=" * 50)
    
    # Setup test environment
    setup_test_environment(args)
    
    # Build pytest command
    cmd = build_pytest_command(args)
    
    print(f"📋 Running command: {' '.join(cmd)}")
    print()
    
    # Run tests
    try:
        result = subprocess.run(cmd, check=False)
        exit_code = result.returncode
        
        print()
        print("=" * 50)
        
        if exit_code == 0:
            print("✅ All tests passed!")
        else:
            print(f"❌ Tests failed with exit code {exit_code}")
        
        # Show report locations
        if args.coverage or args.html_report or args.xml_report:
            print(f"\n📊 Reports generated in: {args.output_dir}/")
            
            if args.coverage:
                print(f"   - Coverage HTML: {args.output_dir}/coverage_html/index.html")
                print(f"   - Coverage XML: {args.output_dir}/coverage.xml")
            
            if args.html_report:
                print(f"   - Test HTML Report: {args.output_dir}/report.html")
            
            if args.xml_report:
                print(f"   - JUnit XML: {args.output_dir}/junit.xml")
        
        return exit_code
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Test execution interrupted by user")
        return 130
    except Exception as e:
        print(f"\n❌ Test execution failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())