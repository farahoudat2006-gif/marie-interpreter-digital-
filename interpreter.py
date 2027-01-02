
import argparse
import re
import sys
from dataclasses import dataclass


# ==========================================
# 1. MACHINE CONSTANTS
# ==========================================

MEM_SIZE = 4096

MIN_VALUE = -32768
MAX_VALUE = 32767

WORD_MASK = 0xFFFF
MAX_STEPS = 100000


# ==========================================
# 2. INSTRUCTION DEFINITIONS
# ==========================================

INSTRUCTIONS_WITH_OPERAND = {
    "LOAD", "STORE", "ADD", "SUBT",
    "MULT", "DIV", "AND", "OR",
    "JUMP", "SKIPCOND"
}

INSTRUCTIONS_WITHOUT_OPERAND = {
    "CLEAR", "NOT", "INPUT", "OUTPUT", "HALT"
}

DATA_DIRECTIVES = {"DEC", "HEX"}

ALL_INSTRUCTIONS = (
    INSTRUCTIONS_WITH_OPERAND |
    INSTRUCTIONS_WITHOUT_OPERAND
)


# ==========================================
# 3. ERROR HANDLING
# ==========================================

class InterpreterError(Exception):

    def __init__(self, message, line_number=None):
        self.message = message
        self.line_number = line_number
        super().__init__(message)


def report_error(error):

    if error.line_number is not None:
        print(
            f"Error (line {error.line_number}): {error.message}",
            file=sys.stderr
        )
    else:
        print(
            f"Error: {error.message}",
            file=sys.stderr
        )


# ==========================================
# 4. DATA STRUCTURES
# ==========================================

@dataclass
class ParsedLine:
    label: str
    operation: str
    operand: str
    line_number: int
    address: int


@dataclass
class DataWord:
    value: int
    line_number: int


# ==========================================
# 5. 16-BIT NUMBER FUNCTIONS
# ==========================================

def to_16bit(value):

    value = value & WORD_MASK

    if value >= 0x8000:
        value -= 0x10000

    return value


def divide_toward_zero(a, b):

    if b == 0:
        raise ZeroDivisionError

    result = abs(a) // abs(b)

    if (a < 0) != (b < 0):
        result = -result

    return result


# ==========================================
# 6. READ SOURCE FILE
# ==========================================

def read_source(filename):

    try:
        with open(
            filename,
            "r",
            encoding="utf-8-sig"
        ) as file:

            return file.readlines()

    except FileNotFoundError:
        raise InterpreterError("File not found")

    except PermissionError:
        raise InterpreterError("Permission denied")

    except UnicodeDecodeError:
        raise InterpreterError("Invalid file encoding")

    except OSError:
        raise InterpreterError("Could not read source file")


# ==========================================
# 7. PARSE SOURCE CODE
# ==========================================

def parse_source(source_lines):

    parsed_lines = []

    for line_number, original_line in enumerate(
        source_lines,
        start=1
    ):

        line = original_line.split("/", 1)[0].strip()

        if not line:
            continue

        label = None

        if "," in line:

            first_part, separator, remaining = line.partition(",")

            possible_label = first_part.strip()

            if possible_label and not any(
                char.isspace() for char in possible_label
            ):

                if not re.fullmatch(
                    r"[A-Za-z][A-Za-z0-9_]*",
                    possible_label
                ):
                    raise InterpreterError(
                        "Invalid label",
                        line_number
                    )

                label = possible_label
                line = remaining.strip()

                if not line:
                    raise InterpreterError(
                        "Label without instruction",
                        line_number
                    )

        parts = line.split()

        if not parts:
            continue

        operation = parts[0].upper()

        if len(parts) > 2:
            raise InterpreterError(
                "Extra operand",
                line_number
            )

        operand = parts[1] if len(parts) == 2 else None

        if (
            operation not in ALL_INSTRUCTIONS
            and operation not in DATA_DIRECTIVES
        ):
            raise InterpreterError(
                f"Unknown instruction: {parts[0]}",
                line_number
            )

        if operation in INSTRUCTIONS_WITH_OPERAND:

            if operand is None:
                raise InterpreterError(
                    "Missing operand",
                    line_number
                )

        elif operation in INSTRUCTIONS_WITHOUT_OPERAND:

            if operand is not None:
                raise InterpreterError(
                    "Extra operand",
                    line_number
                )

        elif operation in DATA_DIRECTIVES:

            if operand is None:
                raise InterpreterError(
                    "Missing operand",
                    line_number
                )

        parsed_lines.append(
            ParsedLine(
                label=label,
                operation=operation,
                operand=operand,
                line_number=line_number,
                address=len(parsed_lines)
            )
        )

    return parsed_lines


# ==========================================
# 8. FIRST PASS: SYMBOL TABLE
# ==========================================

def first_pass(parsed_lines):

    symbol_table = {}

    for item in parsed_lines:

        if item.address >= MEM_SIZE:
            raise InterpreterError(
                "Address out of range",
                item.line_number
            )

        if item.label is not None:

            if item.label in symbol_table:
                raise InterpreterError(
                    "Duplicate label",
                    item.line_number
                )

            symbol_table[item.label] = item.address

    return symbol_table


# ==========================================
# 9. RESOLVE OPERAND
# ==========================================

def resolve_address(operand, symbol_table, line_number):

    if operand in symbol_table:
        return symbol_table[operand]

    try:
        address = int(operand, 16)

    except ValueError:
        raise InterpreterError(
            f"Undefined label: {operand}",
            line_number
        )

    if address < 0 or address >= MEM_SIZE:
        raise InterpreterError(
            "Address out of range",
            line_number
        )

    return address


# ==========================================
# 10. PARSE DATA VALUES
# ==========================================

def parse_data_value(operation, operand, line_number):

    if operation == "DEC":

        try:
            value = int(operand, 10)

        except ValueError:
            raise InterpreterError(
                "Invalid decimal value",
                line_number
            )

        if value < MIN_VALUE or value > MAX_VALUE:
            raise InterpreterError(
                "Number out of range",
                line_number
            )

        return value

    elif operation == "HEX":

        try:
            value = int(operand, 16)

        except ValueError:
            raise InterpreterError(
                "Invalid hexadecimal value",
                line_number
            )

        if value < 0 or value > WORD_MASK:
            raise InterpreterError(
                "Number out of range",
                line_number
            )

        return to_16bit(value)

    return None


# ==========================================
# 11. SECOND PASS: LOAD MEMORY
# ==========================================

def second_pass(parsed_lines, symbol_table):

    memory = [None] * MEM_SIZE

    for item in parsed_lines:

        operation = item.operation
        operand = item.operand
        address = item.address
        line_number = item.line_number

        # Data words
        if operation in DATA_DIRECTIVES:

            value = parse_data_value(
                operation,
                operand,
                line_number
            )

            memory[address] = DataWord(
                value=value,
                line_number=line_number
            )

        # Instructions without operands
        elif operation in INSTRUCTIONS_WITHOUT_OPERAND:

            memory[address] = {
                "operation": operation,
                "operand": None,
                "line_number": line_number
            }

        # Instructions with operands
        elif operation in INSTRUCTIONS_WITH_OPERAND:

            if operation == "SKIPCOND":

                if operand.upper() not in {
                    "000", "400", "800"
                }:
                    raise InterpreterError(
                        "Invalid SKIPCOND operand",
                        line_number
                    )

                resolved_operand = int(operand, 16)

            else:

                resolved_operand = resolve_address(
                    operand,
                    symbol_table,
                    line_number
                )

            memory[address] = {
                "operation": operation,
                "operand": resolved_operand,
                "line_number": line_number
            }

    return memory


# ==========================================
# 12. LOAD PROGRAM
# ==========================================

def load_program(filename):

    source_lines = read_source(filename)

    parsed_lines = parse_source(source_lines)

    symbol_table = first_pass(parsed_lines)

    memory = second_pass(
        parsed_lines,
        symbol_table
    )

    return memory, symbol_table


# ==========================================
# 13. READ MEMORY
# ==========================================

def read_memory(memory, address, line_number):

    if address < 0 or address >= MEM_SIZE:
        raise InterpreterError(
            "Address out of range",
            line_number
        )

    value = memory[address]

    if value is None:
        raise InterpreterError(
            "Reading unused memory",
            line_number
        )

    if isinstance(value, dict):
        raise InterpreterError(
            "Reading instruction as data",
            line_number
        )

    if isinstance(value, DataWord):
        return value.value

    return value


# ==========================================
# 14. EXECUTION ENGINE
# ==========================================

def execute_program(memory, inputs=None, trace=False):

    if inputs is None:
        inputs = []

    input_index = 0

    PC = 0
    AC = 0

    steps = 0
    last_line_number = 1

    outputs = []

    while True:

        # Maximum execution steps
        if steps >= MAX_STEPS:
            raise InterpreterError(
                "Maximum execution steps exceeded",
                last_line_number
            )

        # PC range check
        if PC < 0 or PC >= MEM_SIZE:
            raise InterpreterError(
                "Program counter out of range",
                last_line_number
            )

        # Fetch
        instruction = memory[PC]

        # Executing unused memory
        if instruction is None:
            raise InterpreterError(
                "Executing unused memory",
                last_line_number
            )

        # Executing data
        if isinstance(instruction, DataWord):
            raise InterpreterError(
                "Executing data",
                instruction.line_number
            )

        if not isinstance(instruction, dict):
            raise InterpreterError(
                "Executing data",
                last_line_number
            )

        operation = instruction["operation"]
        operand = instruction["operand"]
        line_number = instruction["line_number"]

        last_line_number = line_number

        current_PC = PC

        # Advance PC
        PC += 1
        steps += 1

        # LOAD
        if operation == "LOAD":

            AC = read_memory(
                memory,
                operand,
                line_number
            )

        # STORE
        elif operation == "STORE":

            if operand < 0 or operand >= MEM_SIZE:
                raise InterpreterError(
                    "Address out of range",
                    line_number
                )

            old_value = memory[operand]

            # Preserve original data line number
            if isinstance(old_value, DataWord):

                memory[operand] = DataWord(
                    value=AC,
                    line_number=old_value.line_number
                )

            else:
                memory[operand] = AC

        # CLEAR
        elif operation == "CLEAR":

            AC = 0

        # ADD
        elif operation == "ADD":

            value = read_memory(
                memory,
                operand,
                line_number
            )

            AC = to_16bit(AC + value)

        # SUBT
        elif operation == "SUBT":

            value = read_memory(
                memory,
                operand,
                line_number
            )

            AC = to_16bit(AC - value)

        # MULT
        elif operation == "MULT":

            value = read_memory(
                memory,
                operand,
                line_number
            )

            AC = to_16bit(AC * value)

        # DIV
        elif operation == "DIV":

            value = read_memory(
                memory,
                operand,
                line_number
            )

            if value == 0:
                raise InterpreterError(
                    "Division by zero",
                    line_number
                )

            AC = to_16bit(
                divide_toward_zero(AC, value)
            )

        # AND
        elif operation == "AND":

            value = read_memory(
                memory,
                operand,
                line_number
            )

            AC = to_16bit(
                (AC & WORD_MASK) &
                (value & WORD_MASK)
            )

        # OR
        elif operation == "OR":

            value = read_memory(
                memory,
                operand,
                line_number
            )

            AC = to_16bit(
                (AC & WORD_MASK) |
                (value & WORD_MASK)
            )

        # NOT
        elif operation == "NOT":

            AC = to_16bit(~AC)

        # INPUT
        elif operation == "INPUT":

            if input_index >= len(inputs):
                raise InterpreterError(
                    "No input left",
                    line_number
                )

            AC = to_16bit(inputs[input_index])

            input_index += 1

        # OUTPUT
        elif operation == "OUTPUT":

            outputs.append(AC)
            print(AC)

        # JUMP
        elif operation == "JUMP":

            PC = operand

        # SKIPCOND
        elif operation == "SKIPCOND":

            condition = operand

            if condition == 0x000:

                if AC < 0:
                    PC += 1

            elif condition == 0x400:

                if AC == 0:
                    PC += 1

            elif condition == 0x800:

                if AC > 0:
                    PC += 1

            else:
                raise InterpreterError(
                    "Invalid SKIPCOND operand",
                    line_number
                )

        # HALT
        elif operation == "HALT":

            if trace:
                print(
                    f"{current_PC:03X}  HALT  AC={AC}",
                    file=sys.stderr
                )

            break

        # TRACE
        if trace:

            if operand is None:
                instruction_text = operation

            else:
                instruction_text = (
                    f"{operation} {operand:03X}"
                )

            print(
                f"{current_PC:03X}  "
                f"{instruction_text}  "
                f"AC={AC}",
                file=sys.stderr
            )

    return outputs


# ==========================================
# 15. COMMAND LINE INTERFACE
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description="MARIE275 Interpreter"
    )

    parser.add_argument(
        "filename",
        help="MARIE assembly source file"
    )

    parser.add_argument(
        "--input",
        nargs="*",
        type=int,
        default=[],
        help="Input values for INPUT instructions"
    )

    parser.add_argument(
        "--trace",
        action="store_true",
        help="Display execution trace"
    )

    args = parser.parse_args()

    try:

        memory, symbol_table = load_program(
            args.filename
        )

        execute_program(
            memory,
            inputs=args.input,
            trace=args.trace
        )

    except InterpreterError as error:

        report_error(error)
        sys.exit(1)

    except Exception:

        print(
            "Error: Internal interpreter error",
            file=sys.stderr
        )

        sys.exit(1)


# ==========================================
# 16. PROGRAM ENTRY POINT
# ==========================================

if __name__ == "__main__":
    main()
