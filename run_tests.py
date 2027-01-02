
import subprocess
import sys
from pathlib import Path


# ==========================================
# 1. PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

TEST_DIR = BASE_DIR / "test_cases"

INTERPRETER = BASE_DIR / "interpreter.py"


# ==========================================
# 2. INPUT VALUES FOR EACH TEST
# ==========================================

TEST_INPUTS = {
    1: [6, 7],
    2: [6, 7],
    3: [4, 9],
    6: [3],
    8: [10],
    9: [8],
    10: [-12],
    11: [5, 7],
}


# ==========================================
# 3. EXPECTED ERRORS
# ==========================================

EXPECTED_ERRORS = {
    5: "Division by zero",
    10: "Executing data",
    14: "Executing unused memory",
}


# ==========================================
# 4. RUN ONE TEST
# ==========================================

def run_test(number):

    source_file = TEST_DIR / f"test{number}.mas"

    expected_file = TEST_DIR / f"test{number}_output.txt"

    # Check that required files exist
    if not source_file.exists():

        print(
            f"TEST {number}: FAIL - Missing source file"
        )

        return False

    if not expected_file.exists():

        print(
            f"TEST {number}: FAIL - Missing expected output file"
        )

        return False

    # Read expected output
    expected_output = expected_file.read_text(
        encoding="utf-8"
    ).strip()

    # Build command
    command = [
        sys.executable,
        str(INTERPRETER),
        str(source_file)
    ]

    # Add input values if needed
    inputs = TEST_INPUTS.get(number, [])

    if inputs:

        command.extend(
            ["--input"] +
            [str(value) for value in inputs]
        )

    # Execute interpreter
    try:

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=15
        )

    except subprocess.TimeoutExpired:

        print(
            f"TEST {number}: FAIL - Test timed out"
        )

        return False

    # Capture output and errors
    actual_output = result.stdout.strip()

    actual_error = result.stderr.strip()

    expected_error = EXPECTED_ERRORS.get(number)

    # --------------------------------------
    # COMPARE OUTPUT
    # --------------------------------------

    if expected_error:

        # Combine stdout and stderr
        actual_combined = actual_output

        if actual_error:

            if actual_combined:
                actual_combined += "\n"

            actual_combined += actual_error

        output_matches = (
            actual_combined == expected_output
        )

        error_matches = (
            result.returncode != 0
            and expected_error.lower() in actual_error.lower()
        )

        passed = (
            output_matches
            and error_matches
        )

    else:

        output_matches = (
            actual_output == expected_output
        )

        passed = (
            output_matches
            and result.returncode == 0
        )

    # --------------------------------------
    # PRINT RESULT
    # --------------------------------------

    if passed:

        print(f"TEST {number}: PASS")

    else:

        print(f"TEST {number}: FAIL")

        print(
            f"Expected output: {expected_output!r}"
        )

        print(
            f"Actual output:   {actual_output!r}"
        )

        if expected_error:

            print(
                f"Expected error: {expected_error}"
            )

            print(
                f"Actual error:   {actual_error!r}"
            )

        print(
            f"Exit code: {result.returncode}"
        )

    return passed


# ==========================================
# 5. MAIN TEST RUNNER
# ==========================================

def main():

    print("====================================")

    print("   MARIE INTERPRETER TEST RUNNER")

    print("====================================")

    # Check interpreter
    if not INTERPRETER.exists():

        print("Error: interpreter.py not found")

        sys.exit(1)

    # Check test directory
    if not TEST_DIR.exists():

        print("Error: test_cases directory not found")

        sys.exit(1)

    # Find numbered test files
    test_files = sorted(
        TEST_DIR.glob("test[0-9]*.mas"),
        key=lambda path: int(
            path.stem.replace("test", "")
        )
    )

    if not test_files:

        print("Error: No test files found")

        sys.exit(1)

    passed = 0

    failed = 0

    # Run all numbered tests
    for test_file in test_files:

        number = int(
            test_file.stem.replace("test", "")
        )

        if run_test(number):

            passed += 1

        else:

            failed += 1

    total = passed + failed

    # --------------------------------------
    # SUMMARY
    # --------------------------------------

    print("\n====================================")

    print("             SUMMARY")

    print("====================================")

    print(f"Total tests: {total}")

    print(f"Passed:      {passed}")

    print(f"Failed:      {failed}")

    if failed == 0:

        print("\nAll tests passed!")

    else:

        print("\nSome tests need attention.")

    print("====================================")

    sys.exit(1 if failed else 0)


# ==========================================
# 6. PROGRAM ENTRY POINT
# ==========================================

if __name__ == "__main__":

    main()
